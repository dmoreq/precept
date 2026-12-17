"""Offline/batch blinded LLM judge runner with ledger caching and shuffled arm order."""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any

from precept_bench.auth import ensure_fresh_proxy_auth
from precept_bench.budget import (
    BudgetExceededError,
    PlannedCall,
    QuotaInfo,
    append_spend_log,
    evaluate_budget,
    fetch_quota,
)
from precept_bench.config import MAX_OUTPUT_TOKENS, ModelSpec, load_models_config
from precept_bench.graders import compute_case_score, make_blind_judge_prompt_fn, run_judge_checks
from precept_bench.ledger import Ledger, make_cache_key


def _is_auth_error(exc: Exception) -> bool:
    msg = str(exc)
    return "401" in msg or "403" in msg or "Unauthorized" in msg or "Judge returned no results" in msg


def judge_records(
    records: list[dict[str, Any]],
    judge_llm: Any,
    judge_slug: str,
    ledger: Ledger,
    seed: int = 20261216,
    max_usd: float | None = None,
    batch_size: int = 100,
    models: dict[str, ModelSpec] | None = None,
    quota_override: QuotaInfo | None = None,
    refresh_auth: bool = True,
) -> list[dict[str, Any]]:
    """Judge unjudged AB/tool_trace records in shuffled batches using ledger cache."""
    models = models or load_models_config()
    judge_spec = models.get("judge", ModelSpec("judge", judge_slug, 0.5, 3.0))
    max_tok = MAX_OUTPUT_TOKENS["judge"]
    params = {"max_tokens": max_tok, "temperature": 0, "seed": 0}

    indices = list(range(len(records)))
    random.Random(seed).shuffle(indices)

    out_records = [dict(r) for r in records]
    for start in range(0, len(indices), batch_size):
        batch_idx = indices[start : start + batch_size]
        planned: list[PlannedCall] = []
        for idx in batch_idx:
            rec = out_records[idx]
            criteria = rec.get("judge_criteria") or []
            if rec.get("arm") == "routing" or rec.get("error") or not criteria:
                continue
            user_prompt = str(rec.get("user_prompt", ""))
            prompt_text = make_blind_judge_prompt_fn(user_prompt)(criteria, str(rec.get("response", "")))
            planned.append(
                PlannedCall(
                    case_id=str(rec["case_id"]),
                    arm=str(rec["arm"]),
                    model_alias="judge",
                    system_prompt=judge_slug,
                    user_prompt=prompt_text,
                    max_output_tokens=max_tok,
                    params=params,
                )
            )

        q_before = quota_override if quota_override is not None else fetch_quota()
        if planned:
            summary = evaluate_budget(planned, ledger, {"judge": judge_spec}, q_before, max_usd=max_usd)
            if summary.exceeded:
                if start == 0:
                    raise BudgetExceededError(
                        f"Estimated judge cost ${summary.estimated_usd:.4f} exceeds cap ${summary.max_allowed_usd:.4f}"
                    )
                print(
                    f"Stopping cleanly before judge batch {start}: "
                    f"est ${summary.estimated_usd:.4f} > cap ${summary.max_allowed_usd:.4f}"
                )
                break

        calls_made = 0
        for idx in batch_idx:
            rec = out_records[idx]
            criteria = rec.get("judge_criteria") or []
            if rec.get("arm") == "routing" or rec.get("error") or not criteria:
                continue

            if refresh_auth:
                if ensure_fresh_proxy_auth():
                    from precept_bench.run import _resolve_kbench_llm

                    judge_llm = _resolve_kbench_llm(judge_slug)

            user_prompt = str(rec.get("user_prompt", ""))
            response_text = str(rec.get("response", ""))
            prompt_text = make_blind_judge_prompt_fn(user_prompt)(criteria, response_text)
            key = make_cache_key(judge_slug, prompt_text, judge_slug, params)
            cached = ledger.get(key)

            if cached is not None:
                judge_results = json.loads(cached.response)
            else:
                try:
                    judge_results = run_judge_checks(
                        response_text, criteria, judge_llm=judge_llm, user_prompt=user_prompt
                    )
                except Exception as exc:
                    if refresh_auth and _is_auth_error(exc):
                        ensure_fresh_proxy_auth(force=True)
                        from precept_bench.run import _resolve_kbench_llm

                        judge_llm = _resolve_kbench_llm(judge_slug)
                        try:
                            judge_results = run_judge_checks(
                                response_text, criteria, judge_llm=judge_llm, user_prompt=user_prompt
                            )
                        except Exception as exc2:
                            rec["judge_error"] = f"{type(exc2).__name__}: {exc2}"
                            continue
                    else:
                        rec["judge_error"] = f"{type(exc).__name__}: {exc}"
                        continue
                ledger.put(cache_key=key, model=judge_slug, response=json.dumps(judge_results, ensure_ascii=False))
                calls_made += 1

            score, all_pass = compute_case_score(rec.get("deterministic", []), judge_results)
            rec["judge"] = judge_results
            rec["score"] = score
            rec["all_pass"] = all_pass
            rec["passed"] = all_pass

        if calls_made > 0:
            q_after = quota_override if quota_override is not None else fetch_quota()
            append_spend_log(f"judge_batch_{start}", q_before, q_after, calls_made)
    return out_records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run blinded LLM judge on generated results.jsonl.")
    parser.add_argument("results_path", type=Path)
    parser.add_argument("-o", "--output", type=Path, default=None)
    parser.add_argument("--max-usd", type=float, default=None)
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20261216)
    args = parser.parse_args(argv)

    ensure_fresh_proxy_auth()
    models = load_models_config()
    judge_slug = models["judge"].slug

    from precept_bench.run import _resolve_kbench_llm

    judge_llm = _resolve_kbench_llm(judge_slug)
    records = [json.loads(line) for line in args.results_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    ledger = Ledger()
    try:
        judged = judge_records(
            records=records,
            judge_llm=judge_llm,
            judge_slug=judge_slug,
            ledger=ledger,
            seed=args.seed,
            batch_size=args.batch_size,
            max_usd=args.max_usd,
            models=models,
        )
    finally:
        ledger.close()

    out_path = args.output or args.results_path.with_name(args.results_path.stem + ".judged.jsonl")
    out_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in judged), encoding="utf-8")
    print(f"Judged {len(judged)} records -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
