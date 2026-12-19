"""CLI: python -m precept_bench.agentic {fetch,run,grade,report}. `run` is a dry run unless --execute."""

from __future__ import annotations

import argparse

from precept_bench.agentic import FIXTURE_DIR, RUNS_DIR
from precept_bench.agentic.fixtures import fetch_fixtures, verify_fixtures
from precept_bench.agentic.grade import grade_run
from precept_bench.agentic.prep import ARMS, arm_label, load_tasks, prep_run
from precept_bench.agentic.report import compare, format_report, load_runs
from precept_bench.agentic.runner import DEFAULT_BUDGET_USD, MAX_TURNS, execute_run, plan_summary


def _csv(value: str) -> list[str]:
    return [item for item in value.split(",") if item]


def _cmd_run(args: argparse.Namespace) -> None:
    verify_fixtures(FIXTURE_DIR)
    task_ids = _csv(args.tasks) or [task["id"] for task in load_tasks(FIXTURE_DIR)]
    plan = []
    for arm in _csv(args.arms):
        ref = args.kernel_ref if arm == "agents" else None
        for task_id in task_ids:
            for run in range(1, args.runs + 1):
                plan.append((arm, task_id, run, ref, RUNS_DIR / arm_label(arm, ref) / task_id / f"r{run}"))
    print(plan_summary([item[-1] for item in plan], args.budget_usd))
    if not args.execute:
        return
    for arm, task_id, run, ref, run_dir in plan:
        if (run_dir / "usage.json").exists():
            continue
        prep_run(FIXTURE_DIR, RUNS_DIR, arm, task_id, run, ref)
        usage = execute_run(run_dir, args.model, args.max_turns, args.budget_usd)
        print(f"{run_dir}: calls={usage['calls']} cost={usage['cost']:.0f} contaminated={usage['contaminated']}")


def _cmd_grade(_: argparse.Namespace) -> None:
    for usage_path in sorted(RUNS_DIR.glob("*/*/r*/usage.json")):
        grade = grade_run(usage_path.parent, FIXTURE_DIR)
        print(f"{usage_path.parent}: solved={grade['solved']}")


def _cmd_report(args: argparse.Namespace) -> None:
    print(format_report(compare(load_runs(RUNS_DIR), args.base, args.new)))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="precept_bench.agentic", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("fetch", help="download and verify the pinned fixture app").set_defaults(
        func=lambda _: print(f"fetched {fetch_fixtures()} files into {FIXTURE_DIR}")
    )
    run = sub.add_parser("run", help="prep and run agent sessions (dry run unless --execute)")
    run.add_argument("--arms", default=",".join(ARMS))
    run.add_argument("--kernel-ref", default=None, help="git ref for the agents-arm kernel (default: working tree)")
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
    rep.set_defaults(func=_cmd_report)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
