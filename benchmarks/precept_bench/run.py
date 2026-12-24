"""CLI entrypoint for running precept skill benchmarks with batch budget protection."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from precept_bench.agentic.ablations import apply_ablations, canonical_ablations
from precept_bench.auth import ensure_fresh_proxy_auth
from precept_bench.budget import (
    BudgetExceededError,
    PlannedCall,
    QuotaInfo,
    append_spend_log,
    evaluate_budget,
    fetch_quota,
    format_budget_table,
)
from precept_bench.cases import discover_suite_files, load_cases, validate_case_skills
from precept_bench.catalog import load_catalog
from precept_bench.config import AGENTS_MD, MAX_OUTPUT_TOKENS, RUNS_DIR, WORK_DIR, ModelSpec, load_models_config
from precept_bench.ledger import Ledger
from precept_bench.prompts import build_system_prompt, build_user_prompt

ARMS = ("bare", "agents", "placebo", "skill")


def materialize_ablation_kernel(
    ablation_names: Sequence[str],
    base_path: Path = AGENTS_MD,
    work_dir: Path = WORK_DIR,
) -> Path:
    """Write an ablated copy of `rules/AGENTS.md` under `work_dir` without modifying the source."""
    ordered = canonical_ablations(ablation_names)
    if not ordered:
        return base_path
    patched = apply_ablations(base_path.read_text(encoding="utf-8"), ordered)
    work_dir.mkdir(parents=True, exist_ok=True)
    out_path = work_dir / f"agents_{'+'.join(ordered)}.md"
    out_path.write_text(patched, encoding="utf-8")
    return out_path


def build_planned_calls(
    suite: str,
    cases: list[dict[str, Any]],
    model_aliases: list[str],
    catalog: list[dict[str, str]],
    seed: int = 0,
    reasoning: str | None = None,
    agents_md_path: Path = AGENTS_MD,
    arms: tuple[str, ...] = ARMS,
) -> list[PlannedCall]:
    """Expand cases x arms x models into PlannedCall objects for budget estimation."""
    planned: list[PlannedCall] = []
    for alias in model_aliases:
        for case in cases:
            user_prompt = build_user_prompt(case)
            if suite == "routing":
                max_tok = int(case.get("max_output_tokens") or MAX_OUTPUT_TOKENS["routing"])
                sys_prompt = build_system_prompt(
                    "routing", catalog=catalog, case_id=case["case_id"], agents_md_path=agents_md_path
                )
                params: dict[str, Any] = {"max_tokens": max_tok, "temperature": 0, "seed": seed}
                if reasoning is not None:
                    params["reasoning"] = reasoning
                planned.append(
                    PlannedCall(
                        case_id=case["case_id"],
                        arm="routing",
                        model_alias=alias,
                        system_prompt=sys_prompt,
                        user_prompt=user_prompt,
                        max_output_tokens=max_tok,
                        params=params,
                    )
                )
            else:
                default_tok = MAX_OUTPUT_TOKENS.get(str(case["kind"]), MAX_OUTPUT_TOKENS["ab"])
                max_tok = int(case.get("max_output_tokens") or default_tok)
                params = {"max_tokens": max_tok, "temperature": 0, "seed": seed}
                if reasoning is not None:
                    params["reasoning"] = reasoning
                for arm in arms:
                    sys_prompt = build_system_prompt(
                        arm=arm, skill_name=case["skill"], catalog=catalog, agents_md_path=agents_md_path
                    )
                    planned.append(
                        PlannedCall(
                            case_id=case["case_id"],
                            arm=arm,
                            model_alias=alias,
                            system_prompt=sys_prompt,
                            user_prompt=user_prompt,
                            max_output_tokens=max_tok,
                            params=params,
                        )
                    )
    return planned


def _resolve_kbench_llm(slug: str) -> Any:
    import os
    from pathlib import Path
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    os.environ.setdefault("LLM_DEFAULT", slug)
    os.environ.setdefault("LLM_DEFAULT_EVAL", slug)
    import kaggle_benchmarks as kbench

    return kbench.kaggle.load_model(slug)


def _run_task_batch(task_fn: Any, cases: list[dict[str, Any]], **kwargs: Any) -> list[dict[str, Any]]:
    """Run Task.evaluate, falling back to per-case task.run() if evaluate rejects params."""
    try:
        runs = task_fn.evaluate(grid={"case": cases}, timeout=60.0, on_failure="continue", **kwargs)
        results = [r.result for r in runs if r.result is not None]
        if len(results) == len(cases):
            return results
    except Exception:
        pass

    results = []
    for case in cases:
        run = task_fn.run(case=case, **kwargs)
        if run.result is not None:
            results.append(run.result)
    return results


def execute_suite(
    suite: str,
    model_aliases: list[str],
    split: str = "test",
    skills: list[str] | None = None,
    seed: int = 0,
    reasoning: str | None = None,
    max_usd: float | None = None,
    batch_size: int = 20,
    limit_per_skill: int | None = None,
    dry_run: bool = False,
    verify_locks: bool = True,
    ledger: Ledger | None = None,
    models: dict[str, ModelSpec] | None = None,
    quota_override: QuotaInfo | None = None,
    agents_md_path: Path = AGENTS_MD,
    arms: tuple[str, ...] = ARMS,
) -> Path | None:
    """Plan, budget-check, and optionally execute a benchmark suite in guarded batches."""
    os.environ.setdefault("ENABLE_LOCAL_CACHING", "true")
    models = models or load_models_config()
    for alias in model_aliases:
        if alias not in models:
            raise ValueError(f"Unknown model alias '{alias}' (available: {list(models)})")
    invalid_arms = [a for a in arms if a not in ARMS]
    if invalid_arms:
        raise ValueError(f"Unknown arm(s): {invalid_arms} (available: {list(ARMS)})")

    files = discover_suite_files(suite, split=split, skills=skills)
    cases = load_cases(files, verify=verify_locks)
    if limit_per_skill is not None:
        per_sk: dict[str, int] = {}
        sliced: list[dict[str, Any]] = []
        for c in cases:
            sk = str(c["skill"])
            if per_sk.get(sk, 0) < limit_per_skill:
                per_sk[sk] = per_sk.get(sk, 0) + 1
                sliced.append(c)
        cases = sliced
    catalog = load_catalog()
    validate_case_skills(cases, catalog)
    planned = build_planned_calls(
        suite, cases, model_aliases, catalog, seed=seed, reasoning=reasoning,
        agents_md_path=agents_md_path, arms=arms,
    )

    own_ledger = ledger is None
    active_ledger = ledger or Ledger()
    try:
        quota = quota_override if quota_override is not None else fetch_quota()
        summary = evaluate_budget(planned, active_ledger, models, quota, max_usd=max_usd)
        print(format_budget_table(summary))
        if dry_run:
            return None
        if summary.exceeded:
            raise BudgetExceededError(
                f"Estimated cost ${summary.estimated_usd:.4f} exceeds cap ${summary.max_allowed_usd:.4f}"
            )

        from precept_bench.tasks import run_routing_case, run_skill_arm_case

        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out_dir = RUNS_DIR / f"{ts}_{split}_{suite}"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / "results.jsonl"

        # R3: subject generation does NOT call judge; run judge.py separately.
        judge_llm = None

        with out_file.open("a", encoding="utf-8") as fh:
            for alias in model_aliases:
                spec = models[alias]
                for start in range(0, len(cases), batch_size):
                    ensure_fresh_proxy_auth()
                    llm = _resolve_kbench_llm(spec.slug)
                    batch = cases[start : start + batch_size]
                    batch_calls = build_planned_calls(
                        suite, batch, [alias], catalog, seed=seed, reasoning=reasoning,
                        agents_md_path=agents_md_path, arms=arms,
                    )
                    q_before = quota_override if quota_override is not None else fetch_quota()
                    b_sum = evaluate_budget(batch_calls, active_ledger, models, q_before, max_usd=max_usd)
                    if b_sum.exceeded:
                        print(f"Stopping cleanly before batch {start}: est ${b_sum.estimated_usd:.4f} > cap")
                        return out_file

                    if suite == "routing":
                        results = _run_task_batch(
                            run_routing_case,
                            batch,
                            catalog=catalog,
                            model_slug=spec.slug,
                            ledger=active_ledger,
                            split=split,
                            seed=seed,
                            reasoning=reasoning,
                            agents_md_path=agents_md_path,
                            llm=llm,
                        )
                    else:
                        results = []
                        for arm in arms:
                            results.extend(
                                _run_task_batch(
                                    run_skill_arm_case,
                                    batch,
                                    arm=arm,
                                    model_slug=spec.slug,
                                    ledger=active_ledger,
                                    catalog=catalog,
                                    split=split,
                                    seed=seed,
                                    reasoning=reasoning,
                                    agents_md_path=agents_md_path,
                                    llm=llm,
                                    judge_llm=judge_llm,
                                )
                            )
                    for rec in results:
                        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    fh.flush()
                    q_after = quota_override if quota_override is not None else fetch_quota()
                    append_spend_log(f"{split}_{suite}_{alias}_{start}", q_before, q_after, len(results))
        return out_file
    finally:
        if own_ledger:
            active_ledger.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run precept skill benchmarks.")
    parser.add_argument("--suite", choices=["routing", "ab"], required=True)
    parser.add_argument("--split", choices=["dev", "test", "legacy"], default="test")
    parser.add_argument("--skills", default="", help="Optional comma-separated skill names")
    parser.add_argument("--models", default="fast", help="Comma-separated model aliases from models.yaml")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--reasoning", choices=["none", "low", "medium", "high"], default=None)
    parser.add_argument("--max-usd", type=float, default=None, help="Hard USD cap for this run")
    parser.add_argument("--limit-per-skill", type=int, default=None, help="Cap cases per skill")
    parser.add_argument("--dry-run", action="store_true", help="Estimate cost without calling LLMs")
    parser.add_argument("--skip-lock-check", action="store_true", help="Allow unlocked cases")
    parser.add_argument("--agents-md", type=Path, default=None, help="Override rules/AGENTS.md path")
    parser.add_argument("--ablation", default="", help="Comma-separated ablation names from agentic.ablations")
    parser.add_argument(
        "--arms", default=",".join(ARMS), help="Comma-separated subset of AB arms (bare,agents,placebo,skill)"
    )
    args = parser.parse_args(argv)

    if args.agents_md is not None and args.ablation:
        parser.error("--agents-md and --ablation are mutually exclusive")
    if args.ablation:
        names = [a.strip() for a in args.ablation.split(",") if a.strip()]
        agents_md_path = materialize_ablation_kernel(names)
    else:
        agents_md_path = args.agents_md or AGENTS_MD
    arms = tuple(a.strip() for a in args.arms.split(",") if a.strip())

    aliases = [m.strip() for m in args.models.split(",") if m.strip()]
    skills = [s.strip() for s in args.skills.split(",") if s.strip()] or None
    out = execute_suite(
        suite=args.suite,
        model_aliases=aliases,
        split=args.split,
        skills=skills,
        seed=args.seed,
        reasoning=args.reasoning,
        max_usd=args.max_usd,
        limit_per_skill=args.limit_per_skill,
        dry_run=args.dry_run,
        verify_locks=not args.skip_lock_check,
        agents_md_path=agents_md_path,
        arms=arms,
    )
    if out is not None:
        print(f"Results written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
