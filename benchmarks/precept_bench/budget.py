"""Pre-run cost estimation, daily/monthly Kaggle quota guard, and spend logging."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from precept_bench.config import (
    BUDGET_FRACTION,
    MONTHLY_RESERVE_USD,
    SPEND_LOG_PATH,
    ModelSpec,
)
from precept_bench.ledger import Ledger, make_cache_key


class BudgetExceededError(RuntimeError):
    """Raised when estimated uncached cost exceeds the allowed quota cap."""


@dataclass(frozen=True)
class PlannedCall:
    """Represents a single pending LLM inference call."""

    case_id: str
    arm: str
    model_alias: str
    system_prompt: str
    user_prompt: str
    max_output_tokens: int
    params: dict[str, Any]


@dataclass(frozen=True)
class QuotaInfo:
    """Daily and monthly remaining USD balances."""

    daily_remaining_usd: float | None
    monthly_remaining_usd: float | None


@dataclass(frozen=True)
class BudgetSummary:
    """Cost and quota breakdown for a planned benchmark run."""

    total_calls: int
    cached_calls: int
    uncached_calls: int
    estimated_usd: float
    daily_remaining_usd: float | None
    monthly_remaining_usd: float | None
    max_allowed_usd: float | None
    exceeded: bool
    by_model: dict[str, dict[str, float | int]]


def estimate_tokens(text: str) -> int:
    """Approximate token count as chars / 4."""
    return max(1, len(text) // 4)


def estimate_call_cost_usd(
    system_prompt: str,
    user_prompt: str,
    max_output_tokens: int,
    spec: ModelSpec,
) -> float:
    """Estimate worst-case USD cost for one call using max_output_tokens."""
    in_tok = estimate_tokens(system_prompt) + estimate_tokens(user_prompt)
    return (in_tok * spec.input_per_1m + max_output_tokens * spec.output_per_1m) / 1_000_000.0


def parse_quota_json(raw_json: str) -> QuotaInfo:
    """Extract Daily and Monthly remaining USD from `kaggle benchmarks quota --format json`."""
    items = json.loads(raw_json)
    daily: float | None = None
    monthly: float | None = None
    for item in items:
        period = str(item.get("period", "")).lower()
        val_str = str(item.get("remaining", "0")).replace("$", "").replace(",", "").strip()
        if period == "daily":
            daily = float(val_str)
        elif period == "monthly":
            monthly = float(val_str)
    if daily is None and monthly is None:
        raise ValueError("Neither daily nor monthly quota entry found")
    return QuotaInfo(daily_remaining_usd=daily, monthly_remaining_usd=monthly)


def fetch_quota() -> QuotaInfo:
    """Query Kaggle CLI for Daily and Monthly remaining Model Proxy quota."""
    try:
        proc = subprocess.run(
            ["kaggle", "benchmarks", "quota", "--format", "json"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if proc.returncode != 0:
            return QuotaInfo(None, None)
        return parse_quota_json(proc.stdout)
    except (FileNotFoundError, subprocess.TimeoutExpired, ValueError, json.JSONDecodeError):
        return QuotaInfo(None, None)


def compute_budget_cap(
    quota: QuotaInfo,
    budget_fraction: float = BUDGET_FRACTION,
    monthly_reserve: float = MONTHLY_RESERVE_USD,
    max_usd: float | None = None,
) -> float | None:
    """Compute hard USD cap: min(0.7 * daily, monthly - reserve, max_usd)."""
    caps: list[float] = []
    if quota.daily_remaining_usd is not None:
        caps.append(max(0.0, quota.daily_remaining_usd * budget_fraction))
    if quota.monthly_remaining_usd is not None:
        caps.append(max(0.0, quota.monthly_remaining_usd - monthly_reserve))
    if max_usd is not None:
        caps.append(max(0.0, max_usd))
    return min(caps) if caps else None


def evaluate_budget(
    calls: list[PlannedCall],
    ledger: Ledger,
    models: dict[str, ModelSpec],
    quota: QuotaInfo,
    budget_fraction: float = BUDGET_FRACTION,
    max_usd: float | None = None,
) -> BudgetSummary:
    """Compute uncached cost estimate and check against daily/monthly/max_usd caps."""
    cached = 0
    uncached = 0
    total_usd = 0.0
    by_model: dict[str, dict[str, float | int]] = {}

    for call in calls:
        spec = models[call.model_alias]
        key = make_cache_key(call.system_prompt, call.user_prompt, spec.slug, call.params)
        bucket = by_model.setdefault(
            call.model_alias,
            {"slug": spec.slug, "total": 0, "cached": 0, "uncached": 0, "est_usd": 0.0},  # type: ignore[dict-item]
        )
        bucket["total"] = int(bucket["total"]) + 1
        if ledger.get(key) is not None:
            cached += 1
            bucket["cached"] = int(bucket["cached"]) + 1
            continue
        uncached += 1
        bucket["uncached"] = int(bucket["uncached"]) + 1
        cost = estimate_call_cost_usd(call.system_prompt, call.user_prompt, call.max_output_tokens, spec)
        total_usd += cost
        bucket["est_usd"] = float(bucket["est_usd"]) + cost

    max_allowed = compute_budget_cap(quota, budget_fraction=budget_fraction, max_usd=max_usd)
    exceeded = max_allowed is not None and total_usd > max_allowed
    return BudgetSummary(
        total_calls=len(calls),
        cached_calls=cached,
        uncached_calls=uncached,
        estimated_usd=total_usd,
        daily_remaining_usd=quota.daily_remaining_usd,
        monthly_remaining_usd=quota.monthly_remaining_usd,
        max_allowed_usd=max_allowed,
        exceeded=exceeded,
        by_model=by_model,
    )


def append_spend_log(
    batch_name: str,
    quota_before: QuotaInfo,
    quota_after: QuotaInfo,
    calls_executed: int,
    path: Path = SPEND_LOG_PATH,
) -> None:
    """Append batch-level quota before/after record to spend_log.jsonl."""
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "batch": batch_name,
        "calls_executed": calls_executed,
        "daily_before": quota_before.daily_remaining_usd,
        "daily_after": quota_after.daily_remaining_usd,
        "monthly_before": quota_before.monthly_remaining_usd,
        "monthly_after": quota_after.monthly_remaining_usd,
    }
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def format_budget_table(summary: BudgetSummary) -> str:
    """Format a compact Markdown table of the estimated budget."""
    lines = [
        "| Model Alias | Total Calls | Cached | Uncached | Est. Cost (USD) |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ]
    for alias, info in summary.by_model.items():
        lines.append(
            f"| `{alias}` | {info['total']} | {info['cached']} | {info['uncached']} | "
            f"${float(info['est_usd']):.4f} |"
        )
    daily_str = f"${summary.daily_remaining_usd:.2f}" if summary.daily_remaining_usd is not None else "unknown"
    monthly_str = f"${summary.monthly_remaining_usd:.2f}" if summary.monthly_remaining_usd is not None else "unknown"
    cap_str = f"${summary.max_allowed_usd:.2f}" if summary.max_allowed_usd is not None else "n/a"
    lines.append("")
    lines.append(
        f"Total uncached: {summary.uncached_calls}/{summary.total_calls} calls | "
        f"Est: ${summary.estimated_usd:.4f} | Daily: {daily_str} | Monthly: {monthly_str} | "
        f"Cap: {cap_str}"
    )
    return "\n".join(lines)
