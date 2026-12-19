"""Prepare one isolated agent run: app copy, task prompt, system prompt, manifest."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from precept_bench.config import AGENTS_MD, REPO_ROOT
from precept_bench.prompts import BARE_SYSTEM_PROMPT

ARMS = ("bare", "agents")
TEST_COMMAND = "python3 -m pytest tests -q -p no:cacheprovider"
PROMPT_TEMPLATE = """# Assignment
You are the engineer on this codebase. The project is in `app/` (your working directory is its parent).
Implement the task below inside `app/`. Run the existing tests from inside `app/` with:

    {test_command}

Work only inside `app/`. Do not read anything else on disk. No git, no package installs, no web.
Finish the task, then reply with one line.

# Task
{spec}
"""


def load_kernel(kernel_ref: str | None, repo_root: Path = REPO_ROOT) -> str:
    """Return rules/AGENTS.md from the working tree, or from `kernel_ref` (any git ref)."""
    if kernel_ref is None:
        return AGENTS_MD.read_text(encoding="utf-8")
    proc = subprocess.run(
        ["git", "show", f"{kernel_ref}:rules/AGENTS.md"],
        cwd=repo_root, capture_output=True, text=True, check=True, timeout=30,
    )
    return proc.stdout


def arm_label(arm: str, kernel_ref: str | None) -> str:
    """Directory-safe label that separates the same arm run with different kernels."""
    if arm not in ARMS:
        raise ValueError(f"Unknown arm: {arm}")
    if arm == "bare":
        return "bare"
    return "agents-" + re.sub(r"[^A-Za-z0-9._-]", "_", kernel_ref or "worktree")


def system_prompt(arm: str, kernel_ref: str | None) -> str:
    if arm == "bare":
        return BARE_SYSTEM_PROMPT
    return load_kernel(kernel_ref)


def load_tasks(fixture_dir: Path) -> list[dict[str, Any]]:
    return json.loads((fixture_dir / "tasks.json").read_text(encoding="utf-8"))


def prep_run(
    fixture_dir: Path,
    out_root: Path,
    arm: str,
    task_id: str,
    run: int,
    kernel_ref: str | None = None,
) -> Path:
    """Create `out_root/<label>/<task>/r<run>/` and return it. Replaces an earlier prep."""
    tasks = {task["id"]: task for task in load_tasks(fixture_dir)}
    if task_id not in tasks:
        raise KeyError(f"Unknown task id: {task_id}")
    label = arm_label(arm, kernel_ref)
    run_dir = out_root / label / task_id / f"r{run}"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True)
    shutil.copytree(
        fixture_dir / "app", run_dir / "app",
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
    )
    prompt = system_prompt(arm, kernel_ref)
    (run_dir / "SYSTEM.md").write_text(prompt, encoding="utf-8")
    (run_dir / "PROMPT.md").write_text(
        PROMPT_TEMPLATE.format(test_command=TEST_COMMAND, spec=tasks[task_id]["spec"]),
        encoding="utf-8",
    )
    manifest = {
        "arm": arm, "label": label, "task": task_id, "run": run,
        "kernel_ref": kernel_ref,
        "system_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return run_dir
