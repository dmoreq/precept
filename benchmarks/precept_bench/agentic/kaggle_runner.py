"""Minimal read-only agent on the Kaggle Model Proxy that can open skills on demand.

It copies how a coding agent offers skills (name, description, and file path; the body is read
only when the model asks), but it is not Claude Code or Codex. It never executes commands.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from precept_bench.agentic.usage import record_opened_skills
from precept_bench.catalog import load_catalog
from precept_bench.prompts import shuffle_catalog_for_case

MAX_TOOL_ROUNDS = 6
MAX_OUTPUT_TOKENS = 1200
MAX_READ_CHARS = 20_000
MAX_HITS = 40
SKILLS_SUBDIR = ".agents/skills"


def skills_section(skills_dir: Path, case_id: str) -> str:
    """Skill list in the form agent hosts use, shuffled per case to remove position bias."""
    lines = [
        f"- {item['name']}: {item['description']} (file: {SKILLS_SUBDIR}/{item['name']}/SKILL.md)"
        for item in shuffle_catalog_for_case(load_catalog(skills_dir), case_id)
    ]
    return (
        "## Skills\n"
        "A skill is a set of local instructions stored in a `SKILL.md` file. If the task matches a skill's "
        "description, open that `SKILL.md` with `read_file` before you act, then follow it. "
        "If no skill matches, continue without one.\n"
        "### Available skills\n" + "\n".join(lines)
    )


def build_tools(root: Path, opened: list[str]) -> list[Callable[..., str]]:
    """Read-only tools confined to `root`; `opened` collects the skills the model reads."""
    root = root.resolve()

    def _resolve(path: str) -> Path:
        target = (root / path).resolve()
        if not target.is_relative_to(root):
            raise ValueError("path is outside the workspace")
        return target

    def read_file(path: str) -> str:
        """Read a text file, given its path relative to the workspace root."""
        text = _resolve(path).read_text(encoding="utf-8")
        record_opened_skills(opened, path)
        return text[:MAX_READ_CHARS]

    def list_files(path: str) -> str:
        """List the entries of a directory, given its path relative to the workspace root."""
        return "\n".join(sorted(entry.name for entry in _resolve(path).iterdir()))

    def search_text(pattern: str, path: str) -> str:
        """Search files under a directory for a regular expression. Returns `path:line: text` rows."""
        regex = re.compile(pattern)
        hits: list[str] = []
        for file in sorted(p for p in _resolve(path).rglob("*") if p.is_file()):
            for number, line in enumerate(file.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if regex.search(line):
                    hits.append(f"{file.relative_to(root)}:{number}: {line[:200]}")
                    if len(hits) >= MAX_HITS:
                        return "\n".join(hits)
        return "\n".join(hits) or "no matches"

    return [read_file, list_files, search_text]


def run_case(
    llm: Any, root: Path, system_prompt: str, user_prompt: str, max_rounds: int = MAX_TOOL_ROUNDS,
) -> dict[str, Any]:
    """Run one agent session and return the opened skills, tokens, and cost."""
    import kaggle_benchmarks as kbench
    from kaggle_benchmarks.tools.base import ToolInvocationLimitExhausted

    opened: list[str] = []
    answer = ""
    exhausted = False
    started = time.monotonic()
    with kbench.chats.new("skill-trigger", system_instructions=system_prompt) as chat:
        try:
            answer = str(llm.prompt(
                user_prompt, tools=build_tools(root, opened),
                extra_api_params={"max_tokens": MAX_OUTPUT_TOKENS, "max_tool_rounds": max_rounds},
            ))
        except ToolInvocationLimitExhausted:
            exhausted = True
        usage = chat.usage
        rounds = sum(1 for message in chat.messages if message.sender is llm)
    return {
        "skills_opened": opened,
        "answer_chars": len(answer),
        "exhausted": exhausted,
        "rounds": rounds,
        "input": int(getattr(usage, "input_tokens", 0) or 0),
        "output": int(getattr(usage, "output_tokens", 0) or 0),
        "cost_usd": float(getattr(usage, "total_cost_nanodollars", 0) or 0) / 1e9,
        "duration_s": round(time.monotonic() - started, 3),
    }
