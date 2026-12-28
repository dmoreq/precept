"""Run one prepared agent session with headless Claude Code or Codex CLI and record its usage."""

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
DEFAULT_REASONING_EFFORT = "medium"
RUNNERS = ("claude", "codex")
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


def build_codex_command(
    run_dir: Path,
    model: str | None = None,
    reasoning_effort: str = DEFAULT_REASONING_EFFORT,
    sandbox: str = "workspace-write",
) -> list[str]:
    """Isolated Codex CLI command; injects kernel via `developer_instructions`."""
    system_text = (run_dir / "SYSTEM.md").read_text(encoding="utf-8")
    prompt_text = (run_dir / "PROMPT.md").read_text(encoding="utf-8")
    cmd = [
        "codex", "exec",
        "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules",
        "--skip-git-repo-check", "-s", sandbox,
        "-C", str(run_dir.resolve()),
        "-c", f'model_reasoning_effort="{reasoning_effort}"',
        "-c", f"developer_instructions={json.dumps(system_text, ensure_ascii=True)}",
    ]
    if model:
        cmd += ["-m", model]
    return [*cmd, prompt_text]


def prepare_codex_env(base_dir: Path = AGENTIC_DIR / "codex_env") -> dict[str, str]:
    """Create isolated HOME and CODEX_HOME containing only a symlink to host `auth.json`."""
    auth_src = Path.home() / ".codex" / "auth.json"
    if not auth_src.is_file():
        raise RuntimeError(f"Codex auth not found at {auth_src}; run `codex login` first")
    iso_home = base_dir / "home"
    iso_codex = base_dir / "codex_home"
    iso_home.mkdir(parents=True, exist_ok=True)
    iso_codex.mkdir(parents=True, exist_ok=True)
    auth_link = iso_codex / "auth.json"
    if auth_link.is_symlink() or auth_link.exists():
        if not auth_link.is_symlink() or auth_link.resolve() != auth_src.resolve():
            auth_link.unlink()
            auth_link.symlink_to(auth_src)
    else:
        auth_link.symlink_to(auth_src)
    return {**os.environ, "HOME": str(iso_home), "CODEX_HOME": str(iso_codex)}


def plan_summary(run_dirs: list[Path], budget_usd: float, runner: str = "claude") -> str:
    """Dry-run text: run count and worst-case spend bound (or subscription note for Codex)."""
    if runner == "codex":
        return f"{len(run_dirs)} runs planned (runner=codex, subscription auth). Pass --execute to run."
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
    runner: str = "claude",
    reasoning_effort: str = DEFAULT_REASONING_EFFORT,
    sandbox: str = "workspace-write",
) -> dict[str, Any]:
    """Run the agent in `run_dir`, then write `usage.json`."""
    if runner not in RUNNERS:
        raise ValueError(f"Unknown runner: {runner!r} (expected one of {RUNNERS})")
    if runner == "claude":
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise RuntimeError("ANTHROPIC_API_KEY is required: --bare never reads OAuth or keychain credentials")
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(AGENTIC_DIR / "claude_config")}
        cmd = build_command(run_dir, model, max_turns, budget_usd)
    else:
        env = prepare_codex_env()
        cmd = build_codex_command(run_dir, model, reasoning_effort, sandbox)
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
    usage["runner"] = runner
    usage["returncode"] = code
    usage["started_at_utc"] = started_at_utc
    usage["duration_s"] = duration_s
    # The hidden tests sit under FIXTURE_DIR; a transcript that names that path is flagged for review.
    usage["contaminated"] = str(FIXTURE_DIR) in transcript
    (run_dir / "usage.json").write_text(json.dumps(usage), encoding="utf-8")
    return usage
