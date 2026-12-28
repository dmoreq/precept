"""Read the transcripts of the agents that `hosts.py` starts into one set of counters."""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from typing import Any

from precept_bench.agentic.usage import WEIGHTS_1H_CACHE, RunUsage, parse_stream, record_opened_skills, weighted_cost

EDIT_TOOLS = frozenset({"edit", "write", "edit_file", "write_file", "create_file", "multiedit", "patch"})


def _events(lines: Sequence[str]) -> Iterator[dict[str, Any]]:
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


class _Counter:
    """Collect model calls and tool calls in transcript order."""

    def __init__(self) -> None:
        self.usage = RunUsage()
        self.last_edit_call = 0

    def call(self, fresh: int, cached: int, written: int, output: int) -> None:
        self.usage.calls += 1
        self.usage.input += fresh
        self.usage.cache_read += cached
        self.usage.cache_write += written
        self.usage.output += output

    def tool(self, name: str, arguments: Any) -> None:
        self.usage.tool_calls += 1
        if name.lower() in EDIT_TOOLS:
            self.last_edit_call = self.usage.calls
            return
        record_opened_skills(self.usage.skills_opened, json.dumps(arguments))
        skill = arguments.get("name") or arguments.get("id") if isinstance(arguments, dict) else None
        if name.lower() == "skill" and skill and skill not in self.usage.skills_opened:
            self.usage.skills_opened.append(str(skill))

    def result(self) -> RunUsage:
        usage = self.usage
        if self.last_edit_call:
            usage.post_last_edit_calls = max(0, usage.calls - self.last_edit_call)
        usage.num_turns = usage.calls
        prompt_total = usage.input + usage.cache_write + usage.cache_read
        usage.cache_hit_ratio = usage.cache_read / prompt_total if prompt_total else 0.0
        return usage


def _parse_opencode(lines: Sequence[str]) -> RunUsage:
    counter = _Counter()
    for event in _events(lines):
        part = event.get("part") or {}
        if event.get("type") == "step_finish":
            tokens = part.get("tokens") or {}
            cache = tokens.get("cache") or {}
            output = tokens.get("output", 0) + tokens.get("reasoning", 0)
            counter.call(tokens.get("input", 0), cache.get("read", 0), cache.get("write", 0), output)
        elif event.get("type") == "tool_use":
            counter.tool(str(part.get("tool", "")), (part.get("state") or {}).get("input"))
        elif event.get("type") == "error":
            counter.usage.is_error = True
    return counter.result()


def _parse_pi(lines: Sequence[str]) -> RunUsage:
    counter = _Counter()
    for event in _events(lines):
        message = event.get("message") or {}
        if event.get("type") == "message_end" and message.get("role") == "assistant":
            raw = message.get("usage") or {}
            counter.call(raw.get("input", 0), raw.get("cacheRead", 0), raw.get("cacheWrite", 0), raw.get("output", 0))
            counter.usage.is_error = message.get("stopReason") == "error"  # a later retry clears it
        elif event.get("type") == "tool_execution_start":
            counter.tool(str(event.get("toolName", "")), event.get("args"))
    return counter.result()


def _parse_agy(lines: Sequence[str]) -> RunUsage:
    counter = _Counter()
    for event in _events(lines):
        step = event.get("step_update") or {}
        done = step.get("state") == "DONE"
        if done and step.get("step_type") == "agent_response" and step.get("usage"):
            raw = step["usage"]
            # `output_tokens` already includes thinking: total_tokens = input_tokens + output_tokens.
            counter.call(raw.get("input_tokens", 0), raw.get("cache_read_tokens", 0), 0, raw.get("output_tokens", 0))
        elif step.get("state") == "ACTIVE" and step.get("step_type") == "tool":
            counter.tool(str(step.get("tool_name", "")), (step.get("tool_info") or {}).get("parameters"))
        elif event.get("event") == "result":
            result = event.get("result") or {}
            # Antigravity ends the whole turn when one command is refused, so the task was never attempted.
            counter.usage.is_error = result.get("status") != "SUCCESS" or bool(result.get("denied_actions"))
    return counter.result()


def _parse_claude(lines: Sequence[str]) -> RunUsage:
    """Add what `parse_stream` misses: final output tokens and the `Skill` tool."""
    usage = parse_stream(lines)
    for event in _events(lines):
        if event.get("type") == "result":
            # Streamed messages carry partial output counts; only the final event has the full number.
            usage.output = int((event.get("usage") or {}).get("output_tokens", usage.output))
        content = (event.get("message") or {}).get("content") if event.get("type") == "assistant" else None
        for block in content if isinstance(content, list) else []:
            name = (block.get("input") or {}).get("skill") if block.get("name") == "Skill" else None
            if name and name not in usage.skills_opened:
                usage.skills_opened.append(str(name))
    return usage


PARSERS = {"opencode": _parse_opencode, "pi": _parse_pi, "agy": _parse_agy, "claude": _parse_claude}


def parse_host_stream(host: str, lines: Sequence[str]) -> dict[str, Any]:
    """Return the usage counters of one transcript, with one weighted cost for every host."""
    usage = PARSERS.get(host, parse_stream)(lines)
    usage.cost = weighted_cost(usage)
    usage.cost_1h_cache = weighted_cost(usage, WEIGHTS_1H_CACHE)
    return usage.as_dict()
