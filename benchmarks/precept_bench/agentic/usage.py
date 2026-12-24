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
_CODEX_TOOLS = frozenset({"command_execution", "file_change", "mcp_tool_call"})
_CODEX_EDIT_RE = re.compile(
    r"(?:\bapply_patch\b|\bsed\s+-i\b|\.write_text\b|\btee\s+|\s>>?\s+|open\([^)]*['\"][wa]['\"]|\bmv\s+|\bcp\s+|\brm\s+)"
)
_CODEX_READ_RE = re.compile(r"(?:^|&&|\|\||;)\s*(?:cat|head|tail|sed\s+-n\s+['\"]?\d+,\d+p['\"]?)\s+(?:\"([^\"]+)\"|'([^']+)'|([^\s;&|]+))")
_ERROR_RE = re.compile(r"(?:\bFAILED\b|\bTraceback\b|\bError:|\bexit code [1-9])")
_PATH_RE = re.compile(r"(?:/[\w.\-]+)+")
_DIGIT_RE = re.compile(r"\b\d+\b")
_SKILL_FILE_RE = re.compile(r"skills/([a-z0-9]+(?:-[a-z0-9]+)*)/SKILL\.md")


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
    skills_opened: list[str] = field(default_factory=list)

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
    is_codex: bool = False
    codex_turns: int = 0
    codex_steps: int = 0
    codex_last_edit_step: int = 0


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


def record_opened_skills(opened: list[str], text: str) -> None:
    """Append each skill whose `SKILL.md` path appears in `text`, in first-open order."""
    for name in _SKILL_FILE_RE.findall(text):
        if name not in opened:
            opened.append(name)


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
    if name == "Read" and path:
        record_opened_skills(usage.skills_opened, str(path))
    elif name == "Bash" and isinstance(params, Mapping):
        record_opened_skills(usage.skills_opened, str(params.get("command", "")))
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


def _record_error_signature(usage: RunUsage, text: str, state: _StreamState) -> None:
    sig = _error_signature(text)
    if sig is None:
        return
    if sig in state.error_signatures:
        usage.repeated_error_signatures += 1
    else:
        state.error_signatures.add(sig)


def _track_tool_results(usage: RunUsage, message: Mapping[str, Any], state: _StreamState) -> None:
    content = message.get("content")
    if not isinstance(content, list):
        return
    for block in content:
        if not isinstance(block, Mapping) or block.get("type") != "tool_result":
            continue
        text = _result_text(block.get("content"))
        if bool(block.get("is_error")) or bool(_ERROR_RE.search(text)):
            _record_error_signature(usage, text, state)


def _track_codex_item(usage: RunUsage, item: Mapping[str, Any], state: _StreamState) -> None:
    item_id = item.get("id")
    if item_id and item_id in state.seen_tools:
        return
    item_type = str(item.get("type", ""))
    if item_type not in _CODEX_TOOLS:
        return
    if item_id:
        state.seen_tools.add(str(item_id))
    state.is_codex = True
    state.codex_steps += 1
    usage.tool_calls += 1
    if item_type == "file_change":
        state.codex_last_edit_step = state.codex_steps
        return
    if item_type != "command_execution":
        return
    command = str(item.get("command", ""))
    output = str(item.get("aggregated_output", ""))
    exit_code = item.get("exit_code")
    named = _SKILL_FILE_RE.findall(command)
    # `cat a/SKILL.md b/SKILL.md` fails when one file is missing: keep only the skills it did print.
    for name in named if exit_code in (0, None) else [n for n in named if f"name: {n}\n" in output]:
        if name not in usage.skills_opened:
            usage.skills_opened.append(name)
    if _CODEX_EDIT_RE.search(command):
        state.codex_last_edit_step = state.codex_steps
        state.read_files.clear()
    else:
        for match in _CODEX_READ_RE.finditer(command):
            path_str = next((g for g in match.groups() if g), "")
            if not path_str or path_str.startswith("-"):
                continue
            if path_str in state.read_files:
                usage.reread_same_file_calls += 1
            else:
                state.read_files.add(path_str)
    if (exit_code not in (0, None)) or bool(_ERROR_RE.search(output)):
        _record_error_signature(usage, output, state)


def _track_codex_turn_usage(usage: RunUsage, raw: Mapping[str, Any], state: _StreamState) -> None:
    state.is_codex = True
    state.codex_turns += 1
    usage.num_turns = state.codex_turns
    cache_read = int(raw.get("cached_input_tokens", 0))
    cache_write = int(raw.get("cache_write_input_tokens", 0))
    total_input = int(raw.get("input_tokens", 0))
    # Codex input_tokens includes cached_input_tokens; subtract so fresh input is not double-counted.
    usage.input += max(0, total_input - cache_read - cache_write)
    usage.cache_read += cache_read
    usage.cache_write += cache_write
    usage.output += int(raw.get("output_tokens", 0))


def parse_stream(lines: Iterable[str], weights: Mapping[str, float] = DEFAULT_WEIGHTS) -> RunUsage:
    """Fold a Claude `stream-json` or Codex `--json` JSONL transcript into one RunUsage."""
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
        elif event_type == "item.completed":
            _track_codex_item(usage, event.get("item") or {}, state)
        elif event_type == "turn.completed":
            _track_codex_turn_usage(usage, event.get("usage") or {}, state)
        elif event_type in ("turn.failed", "error"):
            state.is_codex = True
            usage.is_error = True
    if state.is_codex:
        usage.calls = max(state.codex_turns, state.codex_steps + state.codex_turns)
        if state.codex_last_edit_step > 0:
            usage.post_last_edit_calls = max(0, state.codex_steps - state.codex_last_edit_step)
    elif state.last_edit_call_index > 0:
        usage.post_last_edit_calls = max(0, usage.calls - state.last_edit_call_index)
    usage.cost = weighted_cost(usage, weights)
    usage.cost_1h_cache = weighted_cost(usage, WEIGHTS_1H_CACHE)
    prompt_total = usage.input + usage.cache_write + usage.cache_read
    usage.cache_hit_ratio = (usage.cache_read / prompt_total) if prompt_total > 0 else 0.0
    return usage
