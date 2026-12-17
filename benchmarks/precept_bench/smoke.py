"""Paid smoke test (A13 / R5) verifying real Model Proxy usage, judge separation, and ledger cache."""

from __future__ import annotations

import argparse
from typing import Any

from precept_bench.auth import ensure_fresh_proxy_auth
from precept_bench.budget import BudgetExceededError, fetch_quota
from precept_bench.cases import discover_suite_files, load_cases
from precept_bench.catalog import load_catalog
from precept_bench.config import REPO_ROOT, load_models_config
from precept_bench.judge import judge_records
from precept_bench.ledger import Ledger
from precept_bench.run import ARMS, _resolve_kbench_llm
from precept_bench.tasks import run_routing_case, run_skill_arm_case


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run paid A13 smoke test.")
    parser.add_argument("--max-usd", type=float, default=1.0)
    args = parser.parse_args(argv)

    ensure_fresh_proxy_auth()
    models = load_models_config()
    catalog = load_catalog()
    q_before = fetch_quota()
    if q_before.daily_remaining_usd is not None and q_before.daily_remaining_usd < args.max_usd:
        raise BudgetExceededError(
            f"Daily remaining ${q_before.daily_remaining_usd:.2f} < smoke cap ${args.max_usd:.2f}"
        )

    ab_cases = [
        c
        for c in load_cases(discover_suite_files("ab", split="legacy"), verify=False)
        if c["case_id"] == "cr-01-pos-sql-injection-and-resource-leak"
    ]
    rt_cases = [
        c
        for c in load_cases(discover_suite_files("routing", split="legacy"), verify=False)
        if c["case_id"] == "rt-code-review-pos"
    ]

    ledger = Ledger()
    try:
        rt_rows: list[dict[str, Any]] = []
        ab_rows: list[dict[str, Any]] = []
        for alias in ("fast", "frontier"):
            spec = models[alias]
            llm = _resolve_kbench_llm(spec.slug)
            rt_res = run_routing_case.run(
                llm=llm,
                case=rt_cases[0],
                catalog=catalog,
                model_slug=spec.slug,
                ledger=ledger,
                split="legacy",
                seed=0,
            ).result
            rt_rows.append(rt_res)
            for arm in ARMS:
                ab_res = run_skill_arm_case.run(
                    llm=llm,
                    judge_llm=None,
                    case=ab_cases[0],
                    arm=arm,
                    model_slug=spec.slug,
                    ledger=ledger,
                    catalog=catalog,
                    split="legacy",
                    seed=0,
                ).result
                ab_rows.append(ab_res)

        judge_slug = models["judge"].slug
        judge_llm = _resolve_kbench_llm(judge_slug)
        judged_ab = judge_records(
            records=ab_rows,
            judge_llm=judge_llm,
            judge_slug=judge_slug,
            ledger=ledger,
            max_usd=args.max_usd,
            models=models,
            quota_override=q_before,
        )
        q_after_1 = fetch_quota()

        # Pass 2: verify ledger cache hits (0 API calls)
        subj_hits = 0
        for alias in ("fast", "frontier"):
            spec = models[alias]
            llm = _resolve_kbench_llm(spec.slug)
            r2 = run_routing_case.run(
                llm=llm, case=rt_cases[0], catalog=catalog, model_slug=spec.slug, ledger=ledger, split="legacy", seed=0
            ).result
            subj_hits += int(bool(r2["cache_hit"]))
            for arm in ARMS:
                a2 = run_skill_arm_case.run(
                    llm=llm,
                    judge_llm=None,
                    case=ab_cases[0],
                    arm=arm,
                    model_slug=spec.slug,
                    ledger=ledger,
                    catalog=catalog,
                    split="legacy",
                    seed=0,
                ).result
                subj_hits += int(bool(a2["cache_hit"]))
        judge_records(
            records=ab_rows,
            judge_llm=None,
            judge_slug=judge_slug,
            ledger=ledger,
            models=models,
            quota_override=q_after_1,
            refresh_auth=False,
        )
        q_after_2 = fetch_quota()
    finally:
        ledger.close()

    daily_delta_1 = (
        (q_before.daily_remaining_usd - q_after_1.daily_remaining_usd)
        if q_before.daily_remaining_usd is not None and q_after_1.daily_remaining_usd is not None
        else 0.0
    )
    daily_delta_2 = (
        (q_after_1.daily_remaining_usd - q_after_2.daily_remaining_usd)
        if q_after_1.daily_remaining_usd is not None and q_after_2.daily_remaining_usd is not None
        else 0.0
    )

    smoke_md = REPO_ROOT / ".tmp" / "benchmarks" / "smoke.md"
    smoke_md.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Smoke Test Report (R5 / A13)",
        "",
        f"- Quota before: Daily=${q_before.daily_remaining_usd:.2f}, Monthly=${q_before.monthly_remaining_usd:.2f}",
        f"- Quota after pass 1: Daily=${q_after_1.daily_remaining_usd:.2f}, Monthly=${q_after_1.monthly_remaining_usd:.2f} (delta=${daily_delta_1:.4f})",
        f"- Quota after pass 2: Daily=${q_after_2.daily_remaining_usd:.2f}, Monthly=${q_after_2.monthly_remaining_usd:.2f} (delta=${daily_delta_2:.4f})",
        f"- Pass 2 subject cache hits: {subj_hits}/10",
        "",
        "| Arm | Model | Score | Subject Cost (USD) | Truncated | Error |",
        "| :--- | :--- | ---: | ---: | :---: | :--- |",
    ]
    subj_cost_sum = 0.0
    for rec in rt_rows + judged_ab:
        c_usd = float(rec.get("cost_usd", 0.0))
        subj_cost_sum += c_usd
        lines.append(
            f"| `{rec['arm']}` | `{rec['model']}` | {rec['score']:.2f} | ${c_usd:.5f} | "
            f"{rec['truncated']} | {rec.get('error') or 'none'} |"
        )
    lines.extend(["", f"Total tracked subject cost: ${subj_cost_sum:.5f} | CLI daily delta: ${daily_delta_1:.4f}"])
    smoke_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
