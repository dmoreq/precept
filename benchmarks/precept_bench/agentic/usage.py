"""Per-run billed-token accounting from Claude Code `stream-json` transcripts."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from typing import Any

# Relative weights with one fresh input token = 1. Override when a model prices
# cache or output differently; ratios between arms use the same weights.
DEFAULT_WEIGHTS: dict[str, float] = {
    "input": 1.0,
    "cache_write": 1.25,
    "cache_read": 0.1,
    "output": 5.0,
}

# Sensitivity weights for 1-hour prompt cache TTL (cache_write = 2.0x fresh input).
WEIGHTS_1H_CACHE: dict[str, float] = {
    "input": 1.0,
    "cache_write": 2.0,
    "cache_read": 0.1,
    "output": 5.0,
}

_EDIT_TOOLS = frozenset({"Edit", "Write", "MultiEdit"})
_ERROR_RE = re.compile(r"(?:\bFAILED\b|\bTraceback\b|\bError:|\bexit code [1-9])")
_PATH_RE = re.compile(r"(?:/[\w.\-]+)+")
_DIGIT_RE = re.compile(r"\b\d+\b")


@dataclass
class RunUsage:
    """Token totals, weighted cost, and mechanism counters for one agent run."""

    calls: int = 0
    input: int = 0
    cache_write: int = 0
    cache_read: int = 0
    output: int = 0
    cost: float = 0.0
    cost_1h_cache: float = 0.0
    cache_hit_ratio: float = 0.0
    tool_calls: int = 0
    post_last_edit_calls: int = 0
    repeated_error_signatures: int = 0
    reread_same_file_calls: int = 0
    reported_usd: float | None = None
    num_turns: int | None = None
    is_error: bool = False

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class _StreamState:
    """Mutable per-transcript deduplication and mechanism tracker."""

    seen_messages: set[str] = field(default_factory=set)
    seen_tools: set[str] = field(default_factory=set)
    read_files: set[str] = field(default_factory=set)
    error_signatures: set[str] = field(default_factory=set)
    last_edit_call_index: int = 0


def weighted_cost(usage: RunUsage, weights: Mapping[str, float] = DEFAULT_WEIGHTS) -> float:
    """Return the weighted token cost in fresh-input-token equivalents."""
    return sum(weights[name] * getattr(usage, name) for name in weights)


def _parse_line(line: str) -> dict[str, Any] | None:
    try:
        event = json.loads(line)
    except ValueError:
        return None
    return event if isinstance(event, dict) else None


def _result_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [str(item.get("text", "")) for item in content if isinstance(item, dict)]
        return "\n".join(parts)
    return ""


def _error_signature(text: str) -> str | None:
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if _ERROR_RE.search(stripped):
            normalized = _PATH_RE.sub("<path>", stripped)
            normalized = _DIGIT_RE.sub("<n>", normalized)
            return " ".join(normalized.split())[:160]
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if not first:
        return None
    return " ".join(_DIGIT_RE.sub("<n>", _PATH_RE.sub("<path>", first)).split())[:160]


def _track_tool_use(usage: RunUsage, block: Mapping[str, Any], state: _StreamState) -> None:
    tool_id = block.get("id")
    if tool_id and tool_id in state.seen_tools:
        return
    if tool_id:
        state.seen_tools.add(str(tool_id))
    usage.tool_calls += 1
    name = str(block.get("name", ""))
    params = block.get("input") or {}
    path = params.get("file_path") if isinstance(params, Mapping) else None
    if name in _EDIT_TOOLS:
        state.last_edit_call_index = usage.calls
        if path:
            state.read_files.discard(str(path))
    elif name == "Read" and path:
        path_str = str(path)
        if path_str in state.read_files:
            usage.reread_same_file_calls += 1
        else:
            state.read_files.add(path_str)


def _add_call(usage: RunUsage, message: Mapping[str, Any], state: _StreamState) -> None:
    """Count one API call once; stream-json repeats the message id per content block."""
    raw = message.get("usage")
    message_id = message.get("id")
    if raw and message_id not in state.seen_messages:
        state.seen_messages.add(message_id)
        usage.calls += 1
        usage.input += int(raw.get("input_tokens", 0))
        usage.cache_write += int(raw.get("cache_creation_input_tokens", 0))
        usage.cache_read += int(raw.get("cache_read_input_tokens", 0))
        usage.output += int(raw.get("output_tokens", 0))
    content = message.get("content")
    if not isinstance(content, list):
        return
    for block in content:
        if isinstance(block, Mapping) and block.get("type") == "tool_use":
            _track_tool_use(usage, block, state)


def _track_tool_results(usage: RunUsage, message: Mapping[str, Any], state: _StreamState) -> None:
    content = message.get("content")
    if not isinstance(content, list):
        return
    for block in content:
        if not isinstance(block, Mapping) or block.get("type") != "tool_result":
            continue
        text = _result_text(block.get("content"))
        is_fail = bool(block.get("is_error")) or bool(_ERROR_RE.search(text))
        if not is_fail:
            continue
        sig = _error_signature(text)
        if sig is None:
            continue
        if sig in state.error_signatures:
            usage.repeated_error_signatures += 1
        else:
            state.error_signatures.add(sig)


def parse_stream(lines: Iterable[str], weights: Mapping[str, float] = DEFAULT_WEIGHTS) -> RunUsage:
    """Fold a stream-json transcript into one RunUsage."""
    usage = RunUsage()
    state = _StreamState()
    for line in lines:
        event = _parse_line(line)
        if event is None:
            continue
        event_type = event.get("type")
        if event_type == "assistant":
            _add_call(usage, event.get("message") or {}, state)
        elif event_type == "user":
            _track_tool_results(usage, event.get("message") or {}, state)
        elif event_type == "result":
            usage.reported_usd = event.get("total_cost_usd")
            usage.num_turns = event.get("num_turns")
            usage.is_error = bool(event.get("is_error"))
    usage.cost = weighted_cost(usage, weights)
    usage.cost_1h_cache = weighted_cost(usage, WEIGHTS_1H_CACHE)
    prompt_total = usage.input + usage.cache_write + usage.cache_read
    usage.cache_hit_ratio = (usage.cache_read / prompt_total) if prompt_total > 0 else 0.0
    if state.last_edit_call_index > 0:
        usage.post_last_edit_calls = max(0, usage.calls - state.last_edit_call_index)
    return usage
