"""Per-run billed-token accounting from Claude Code `stream-json` transcripts."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from typing import Any

# Relative weights with one fresh input token = 1. Override when a model prices
# cache or output differently; ratios between arms use the same weights.
DEFAULT_WEIGHTS: dict[str, float] = {
    "input": 1.0,
    "cache_write": 1.25,
    "cache_read": 0.1,
    "output": 5.0,
}


@dataclass
class RunUsage:
    """Token totals and weighted cost for one agent run."""

    calls: int = 0
    input: int = 0
    cache_write: int = 0
    cache_read: int = 0
    output: int = 0
    cost: float = 0.0
    reported_usd: float | None = None
    num_turns: int | None = None
    is_error: bool = False

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def weighted_cost(usage: RunUsage, weights: Mapping[str, float] = DEFAULT_WEIGHTS) -> float:
    """Return the weighted token cost in fresh-input-token equivalents."""
    return sum(weights[name] * getattr(usage, name) for name in weights)


def _parse_line(line: str) -> dict[str, Any] | None:
    try:
        event = json.loads(line)
    except ValueError:
        return None
    return event if isinstance(event, dict) else None


def _add_call(usage: RunUsage, message: Mapping[str, Any], seen: set[str]) -> None:
    """Count one API call once; stream-json repeats the message id per content block."""
    raw = message.get("usage")
    message_id = message.get("id")
    if not raw or message_id in seen:
        return
    seen.add(message_id)
    usage.calls += 1
    usage.input += int(raw.get("input_tokens", 0))
    usage.cache_write += int(raw.get("cache_creation_input_tokens", 0))
    usage.cache_read += int(raw.get("cache_read_input_tokens", 0))
    usage.output += int(raw.get("output_tokens", 0))


def parse_stream(lines: Iterable[str], weights: Mapping[str, float] = DEFAULT_WEIGHTS) -> RunUsage:
    """Fold a stream-json transcript into one RunUsage."""
    usage = RunUsage()
    seen: set[str] = set()
    for line in lines:
        event = _parse_line(line)
        if event is None:
            continue
        if event.get("type") == "assistant":
            _add_call(usage, event.get("message") or {}, seen)
        elif event.get("type") == "result":
            usage.reported_usd = event.get("total_cost_usd")
            usage.num_turns = event.get("num_turns")
            usage.is_error = bool(event.get("is_error"))
    usage.cost = weighted_cost(usage, weights)
    return usage
