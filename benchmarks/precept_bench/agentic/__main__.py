"""CLI: python -m precept_bench.agentic {fetch,run,grade,report}. `run` is a dry run unless --execute."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from precept_bench.agentic import FIXTURE_DIR, RUNS_DIR
from precept_bench.agentic.ablations import parse_spec
from precept_bench.agentic.fixtures import fetch_fixtures, verify_fixtures
from precept_bench.agentic.grade import grade_run
from precept_bench.agentic.prep import ARMS, arm_label, load_tasks, prep_run
from precept_bench.agentic.report import compare, format_report, load_runs
from precept_bench.agentic.runner import DEFAULT_BUDGET_USD, MAX_TURNS, execute_run, plan_summary

ScheduleItem = tuple[str, str, int, str | None, tuple[str, ...], Path, int]
ArmSpec = tuple[str, str | None, tuple[str, ...]]


def _csv(value: str) -> list[str]:
    return [item for item in value.split(",") if item]


def _resolve_specs(args: argparse.Namespace) -> list[ArmSpec]:
    if args.specs:
        return [parse_spec(raw) for raw in _csv(args.specs)]
    return [
        (arm, args.kernel_ref if arm == "agents" else None, ())
        for arm in _csv(args.arms)
    ]


def build_schedule(
    specs: list[ArmSpec],
    task_ids: list[str],
    runs: int,
    order: str = "interleaved",
    runs_dir: Path = RUNS_DIR,
) -> list[ScheduleItem]:
    """Build deterministic execution order; interleaved rotates arm slots across runs and tasks."""
    if order not in ("interleaved", "sequential"):
        raise ValueError(f"Unknown order: {order}")
    plan: list[ScheduleItem] = []
    if order == "sequential":
        for arm, ref, ablations in specs:
            label = arm_label(arm, ref, ablations)
            for task_id in task_ids:
                for run in range(1, runs + 1):
                    plan.append((arm, task_id, run, ref, ablations, runs_dir / label / task_id / f"r{run}", len(plan)))
        return plan
    n_specs = len(specs)
    for run in range(1, runs + 1):
        for task_idx, task_id in enumerate(task_ids):
            offset = (run - 1 + task_idx) % n_specs
            rotated = specs[offset:] + specs[:offset]
            for arm, ref, ablations in rotated:
                label = arm_label(arm, ref, ablations)
                plan.append((arm, task_id, run, ref, ablations, runs_dir / label / task_id / f"r{run}", len(plan)))
    return plan


def _cmd_run(args: argparse.Namespace) -> None:
    verify_fixtures(FIXTURE_DIR)
    task_ids = _csv(args.tasks) or [task["id"] for task in load_tasks(FIXTURE_DIR)]
    specs = _resolve_specs(args)
    plan = build_schedule(specs, task_ids, args.runs, order=args.order, runs_dir=RUNS_DIR)
    print(plan_summary([item[5] for item in plan], args.budget_usd))
    for item in plan[:min(len(plan), len(specs) * 2)]:
        print(f"  slot {item[6]}: {item[5].relative_to(RUNS_DIR)}")
    if not args.execute:
        return
    for arm, task_id, run, ref, ablations, run_dir, slot_index in plan:
        if (run_dir / "usage.json").exists():
            continue
        prep_run(FIXTURE_DIR, RUNS_DIR, arm, task_id, run, ref, ablations=ablations, slot_index=slot_index)
        usage = execute_run(run_dir, args.model, args.max_turns, args.budget_usd)
        print(f"{run_dir}: calls={usage['calls']} cost={usage['cost']:.0f} contaminated={usage['contaminated']}")


def _cmd_grade(_: argparse.Namespace) -> None:
    for usage_path in sorted(RUNS_DIR.glob("*/*/r*/usage.json")):
        grade = grade_run(usage_path.parent, FIXTURE_DIR)
        print(f"{usage_path.parent}: solved={grade['solved']} loc+={grade.get('loc_added', 0)}")


def _cmd_report(args: argparse.Namespace) -> None:
    result = compare(load_runs(RUNS_DIR), args.base, args.new, target_metric=args.target_metric)
    print(json.dumps(result, indent=2) if args.json else format_report(result))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="precept_bench.agentic", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("fetch", help="download and verify the pinned fixture app").set_defaults(
        func=lambda _: print(f"fetched {fetch_fixtures()} files into {FIXTURE_DIR}")
    )
    run = sub.add_parser("run", help="prep and run agent sessions (dry run unless --execute)")
    run.add_argument("--arms", default=",".join(ARMS))
    run.add_argument("--kernel-ref", default=None, help="git ref for the agents-arm kernel (default: working tree)")
    run.add_argument(
        "--specs", default="",
        help="comma-separated specs (e.g. agents@HEAD,agents@HEAD+loop-redirect); overrides --arms/--kernel-ref",
    )
    run.add_argument("--order", choices=("interleaved", "sequential"), default="interleaved")
    run.add_argument("--tasks", default="", help="comma-separated task ids (default: all)")
    run.add_argument("--runs", type=int, default=1)
    run.add_argument("--model", default=None)
    run.add_argument("--max-turns", type=int, default=MAX_TURNS)
    run.add_argument("--budget-usd", type=float, default=DEFAULT_BUDGET_USD, help="per-run spend cap")
    run.add_argument("--execute", action="store_true", help="spend API credit; without it only print the plan")
    run.set_defaults(func=_cmd_run)
    sub.add_parser("grade", help="grade every finished run").set_defaults(func=_cmd_grade)
    rep = sub.add_parser("report", help="paired cost comparison between two run labels")
    rep.add_argument("--base", required=True)
    rep.add_argument("--new", required=True)
    rep.add_argument("--target-metric", default=None, help="mechanism metric for gate G3")
    rep.add_argument("--json", action="store_true", help="emit JSON evidence bundle")
    rep.set_defaults(func=_cmd_report)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
