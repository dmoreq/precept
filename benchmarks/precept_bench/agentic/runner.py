"""Run one prepared agent session with headless Claude Code and record its usage."""

from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from precept_bench.agentic import AGENTIC_DIR, FIXTURE_DIR
from precept_bench.agentic.usage import parse_stream

MAX_TURNS = 120
RUN_TIMEOUT_S = 2700
DEFAULT_BUDGET_USD = 5.0
ALLOWED_TOOLS = ("Bash", "Read", "Edit", "Write", "Glob", "Grep")


def build_command(run_dir: Path, model: str | None, max_turns: int, budget_usd: float) -> list[str]:
    """Headless Claude Code command; `--bare` skips user hooks, plugins, and auto-discovered rules."""
    cmd = [
        "claude", "--bare", "-p", (run_dir / "PROMPT.md").read_text(encoding="utf-8"),
        "--output-format", "stream-json", "--verbose",
        "--max-turns", str(max_turns), "--max-budget-usd", f"{budget_usd:g}",
        "--append-system-prompt", (run_dir / "SYSTEM.md").read_text(encoding="utf-8"),
    ]
    if model:
        cmd += ["--model", model]
    return cmd + ["--allowedTools", *ALLOWED_TOOLS]


def plan_summary(run_dirs: list[Path], budget_usd: float) -> str:
    """Dry-run text: run count and the worst-case spend bound (runs x per-run cap)."""
    return (
        f"{len(run_dirs)} runs planned; per-run cap ${budget_usd:g}; "
        f"worst-case spend ${len(run_dirs) * budget_usd:,.2f}. Pass --execute to run."
    )


def execute_run(
    run_dir: Path,
    model: str | None = None,
    max_turns: int = MAX_TURNS,
    budget_usd: float = DEFAULT_BUDGET_USD,
    timeout: int = RUN_TIMEOUT_S,
) -> dict[str, Any]:
    """Run the agent in `run_dir`, then write `usage.json`. Needs ANTHROPIC_API_KEY (`--bare` ignores OAuth)."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY is required: --bare never reads OAuth or keychain credentials")
    env = {**os.environ, "CLAUDE_CONFIG_DIR": str(AGENTIC_DIR / "claude_config")}
    cmd = build_command(run_dir, model, max_turns, budget_usd)
    started_at_utc = datetime.now(timezone.utc).isoformat()
    t0 = time.monotonic()
    with (run_dir / "out.jsonl").open("w") as out, (run_dir / "err.log").open("w") as err:
        try:
            code: int | str = subprocess.run(
                cmd, cwd=run_dir, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=timeout,
            ).returncode
        except subprocess.TimeoutExpired:
            code = "timeout"
    duration_s = round(time.monotonic() - t0, 3)
    transcript = (run_dir / "out.jsonl").read_text(encoding="utf-8")
    usage = parse_stream(transcript.splitlines()).as_dict()
    usage["returncode"] = code
    usage["started_at_utc"] = started_at_utc
    usage["duration_s"] = duration_s
    # The hidden tests sit under FIXTURE_DIR; a transcript that names that path is flagged for review.
    usage["contaminated"] = str(FIXTURE_DIR) in transcript
    (run_dir / "usage.json").write_text(json.dumps(usage), encoding="utf-8")
    return usage
