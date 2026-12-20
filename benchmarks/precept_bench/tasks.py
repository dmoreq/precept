"""Kaggle Benchmarks task definitions and execution wrappers with ledger caching."""

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
os.environ.setdefault("LLM_DEFAULT", "google/gemini-3.6-flash")
os.environ.setdefault("LLM_DEFAULT_EVAL", "google/gemini-3.6-flash")
os.environ.setdefault("ENABLE_LOCAL_CACHING", "true")

import kaggle_benchmarks as kbench  # noqa: E402

from precept_bench.auth import ensure_fresh_proxy_auth  # noqa: E402
from precept_bench.budget import estimate_tokens  # noqa: E402
from precept_bench.config import AGENTS_MD, MAX_OUTPUT_TOKENS  # noqa: E402
from precept_bench.graders import compute_case_score, run_deterministic_checks, run_judge_checks  # noqa: E402
from precept_bench.ledger import Ledger, make_cache_key  # noqa: E402
from precept_bench.prompts import build_system_prompt, build_user_prompt  # noqa: E402


def _extract_usage(chat: Any) -> tuple[int, int, float]:
    """Extract (input_tokens, output_tokens, cost_usd) from a kaggle_benchmarks Chat."""
    usage = getattr(chat, "usage", None)
    if usage is None:
        return 0, 0, 0.0
    in_tok = int(getattr(usage, "input_tokens", 0) or 0)
    out_tok = int(getattr(usage, "output_tokens", 0) or 0)
    nano = getattr(usage, "total_cost_nanodollars", None)
    cost_usd = float(nano) / 1_000_000_000.0 if nano is not None else 0.0
    return in_tok, out_tok, cost_usd


def invoke_cached_prompt(
    llm: Any,
    model_slug: str,
    system_prompt: str,
    user_prompt: str,
    max_output_tokens: int,
    ledger: Ledger,
    seed: int = 0,
    reasoning: str | None = None,
) -> tuple[str, bool, int, float]:
    """Return (response_text, cache_hit, output_tokens, cost_usd) using Ledger before calling llm.prompt."""
    params: dict[str, Any] = {"max_tokens": max_output_tokens, "temperature": 0, "seed": seed}
    if reasoning is not None:
        params["reasoning"] = reasoning
    key = make_cache_key(system_prompt, user_prompt, model_slug, params)
    cached = ledger.get(key)
    if cached is not None:
        return cached.response, True, cached.output_tokens, cached.cost_usd

    prompt_kwargs: dict[str, Any] = {
        "seed": seed,
        "temperature": 0,
        "extra_api_params": {"max_tokens": max_output_tokens},
    }
    if reasoning is not None:
        prompt_kwargs["reasoning"] = reasoning

    try:
        with kbench.chats.new("eval", system_instructions=system_prompt) as chat:
            response = str(llm.prompt(user_prompt, **prompt_kwargs))
            in_tok, out_tok, cost_usd = _extract_usage(chat)
    except Exception as exc:
        msg = str(exc)
        if "401" in msg or "403" in msg or "Unauthorized" in msg:
            ensure_fresh_proxy_auth(force=True)
            fresh_llm = kbench.kaggle.load_model(model_slug)
            with kbench.chats.new("eval", system_instructions=system_prompt) as chat:
                response = str(fresh_llm.prompt(user_prompt, **prompt_kwargs))
                in_tok, out_tok, cost_usd = _extract_usage(chat)
        else:
            raise

    if out_tok == 0:
        out_tok = estimate_tokens(response)
    ledger.put(
        cache_key=key,
        model=model_slug,
        response=response,
        input_tokens=in_tok,
        output_tokens=out_tok,
        cost_usd=cost_usd,
    )
    return response, False, out_tok, cost_usd


@kbench.task(name="precept_routing_case", store_task=False, store_run=False)
def run_routing_case(
    llm: Any,
    case: dict[str, Any],
    catalog: list[dict[str, str]],
    model_slug: str,
    ledger: Ledger,
    split: str = "test",
    seed: int = 0,
    reasoning: str | None = None,
    agents_md_path: Path = AGENTS_MD,
) -> dict:
    """Evaluate a single routing case with case-shuffled catalog."""
    max_tok = int(case.get("max_output_tokens") or MAX_OUTPUT_TOKENS["routing"])
    system_prompt = build_system_prompt(
        "routing", catalog=catalog, case_id=case["case_id"], agents_md_path=agents_md_path
    )
    user_prompt = build_user_prompt(case)
    error_msg: str | None = None
    response_text = ""
    cache_hit = False
    out_tok = 0
    cost_usd = 0.0

    try:
        response_text, cache_hit, out_tok, cost_usd = invoke_cached_prompt(
            llm=llm,
            model_slug=model_slug,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_output_tokens=max_tok,
            ledger=ledger,
            seed=seed,
            reasoning=reasoning,
        )
    except Exception as exc:
        error_msg = f"{type(exc).__name__}: {exc}"

    checks = case.get("deterministic_checks") or [{"type": "json_skill_equals"}]
    det_results = run_deterministic_checks(response_text, checks, case=case) if not error_msg else []
    score, all_pass = compute_case_score(det_results, []) if not error_msg else (0.0, False)
    truncated = out_tok >= 0.95 * max_tok
    return {
        "case_id": case["case_id"],
        "skill": case["skill"],
        "expected_skill": case.get("expected_skill", case["skill"]),
        "kind": case["kind"],
        "type": case["type"],
        "split": split,
        "seed": seed,
        "arm": "routing",
        "model": model_slug,
        "cache_hit": cache_hit,
        "cost_usd": cost_usd,
        "truncated": truncated,
        "error": error_msg,
        "response": response_text,
        "deterministic": det_results,
        "judge": [],
        "score": score,
        "all_pass": all_pass,
        "passed": all_pass,
    }


@kbench.task(name="precept_skill_arm_case", store_task=False, store_run=False)
def run_skill_arm_case(
    llm: Any,
    judge_llm: Any,
    case: dict[str, Any],
    arm: str,
    model_slug: str,
    ledger: Ledger,
    catalog: list[dict[str, str]] | None = None,
    split: str = "test",
    seed: int = 0,
    reasoning: str | None = None,
    agents_md_path: Path = AGENTS_MD,
) -> dict:
    """Evaluate a single ab or tool_trace case under one arm (bare | agents | placebo | skill)."""
    kind = str(case["kind"])
    default_tok = MAX_OUTPUT_TOKENS.get(kind, MAX_OUTPUT_TOKENS["ab"])
    max_tok = int(case.get("max_output_tokens") or default_tok)
    system_prompt = build_system_prompt(
        arm=arm, skill_name=case["skill"], catalog=catalog, agents_md_path=agents_md_path
    )
    user_prompt = build_user_prompt(case)

    error_msg: str | None = None
    response_text = ""
    cache_hit = False
    out_tok = 0
    cost_usd = 0.0

    try:
        response_text, cache_hit, out_tok, cost_usd = invoke_cached_prompt(
            llm=llm,
            model_slug=model_slug,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_output_tokens=max_tok,
            ledger=ledger,
            seed=seed,
            reasoning=reasoning,
        )
    except Exception as exc:
        error_msg = f"{type(exc).__name__}: {exc}"

    det_results = (
        run_deterministic_checks(response_text, case.get("deterministic_checks"), case=case)
        if not error_msg
        else []
    )
    criteria = case.get("judge_criteria") or []
    judge_results = (
        run_judge_checks(response_text, criteria, judge_llm=judge_llm, user_prompt=user_prompt)
        if not error_msg and judge_llm is not None and criteria
        else None
    )
    if error_msg:
        score: float | None = 0.0
        all_pass: bool | None = False
    elif criteria and judge_results is None:
        score = None
        all_pass = None
    else:
        score, all_pass = compute_case_score(det_results, judge_results or [])
    truncated = out_tok >= 0.95 * max_tok
    return {
        "case_id": case["case_id"],
        "skill": case["skill"],
        "expected_skill": case.get("expected_skill", case["skill"]),
        "kind": kind,
        "type": case["type"],
        "split": split,
        "seed": seed,
        "arm": arm,
        "model": model_slug,
        "cache_hit": cache_hit,
        "cost_usd": cost_usd,
        "truncated": truncated,
        "error": error_msg,
        "user_prompt": user_prompt,
        "judge_criteria": case.get("judge_criteria") or [],
        "response": response_text,
        "deterministic": det_results,
        "judge": judge_results,
        "score_det": score,
        "score": score,
        "all_pass": all_pass,
        "passed": all_pass,
    }
