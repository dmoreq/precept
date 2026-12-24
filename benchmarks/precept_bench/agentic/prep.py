"""Prepare one isolated agent run: app copy, task prompt, system prompt, manifest."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from precept_bench.agentic.ablations import apply_ablations, canonical_ablations
from precept_bench.config import AGENTS_MD, REPO_ROOT, SKILLS_DIR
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


def arm_label(arm: str, kernel_ref: str | None, ablations: Sequence[str] = ()) -> str:
    """Directory-safe label that separates the same arm run with different kernels or ablations."""
    if arm not in ARMS:
        raise ValueError(f"Unknown arm: {arm}")
    ordered = canonical_ablations(ablations)
    if arm == "bare":
        if ordered:
            raise ValueError("Ablations are not allowed on bare arm")
        return "bare"
    base = "agents-" + re.sub(r"[^A-Za-z0-9._-]", "_", kernel_ref or "worktree")
    return base if not ordered else f"{base}+{'+'.join(ordered)}"


def system_prompt(arm: str, kernel_ref: str | None, ablations: Sequence[str] = ()) -> str:
    ordered = canonical_ablations(ablations)
    if arm == "bare":
        if ordered:
            raise ValueError("Ablations are not allowed on bare arm")
        return BARE_SYSTEM_PROMPT
    kernel = load_kernel(kernel_ref)
    return apply_ablations(kernel, ordered) if ordered else kernel


def install_skills(run_dir: Path, skills_dir: Path = SKILLS_DIR, exclude: Sequence[str] = ()) -> None:
    """Copy skills to `run_dir/.agents/skills` and make `run_dir` its own git root.

    The git root stops Codex from walking up into this repository's `AGENTS.md`.
    """
    shutil.copytree(
        skills_dir, run_dir / ".agents" / "skills",
        ignore=shutil.ignore_patterns("__pycache__", ".DS_Store", *exclude),
    )
    init_git_root(run_dir)


def init_git_root(run_dir: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=run_dir, check=True, timeout=30)


def load_tasks(fixture_dir: Path) -> list[dict[str, Any]]:
    return json.loads((fixture_dir / "tasks.json").read_text(encoding="utf-8"))


def prep_run(
    fixture_dir: Path,
    out_root: Path,
    arm: str,
    task_id: str,
    run: int,
    kernel_ref: str | None = None,
    ablations: Sequence[str] = (),
    slot_index: int | None = None,
    runner: str = "claude",
) -> Path:
    """Create `out_root/<label>/<task>/r<run>/` and return it. Replaces an earlier prep."""
    tasks = {task["id"]: task for task in load_tasks(fixture_dir)}
    if task_id not in tasks:
        raise KeyError(f"Unknown task id: {task_id}")
    ordered = canonical_ablations(ablations)
    label = arm_label(arm, kernel_ref, ordered)
    run_dir = out_root / label / task_id / f"r{run}"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True)
    shutil.copytree(
        fixture_dir / "app", run_dir / "app",
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
    )
    prompt = system_prompt(arm, kernel_ref, ordered)
    (run_dir / "SYSTEM.md").write_text(prompt, encoding="utf-8")
    (run_dir / "PROMPT.md").write_text(
        PROMPT_TEMPLATE.format(test_command=TEST_COMMAND, spec=tasks[task_id]["spec"]),
        encoding="utf-8",
    )
    manifest = {
        "arm": arm, "label": label, "task": task_id, "run": run,
        "runner": runner,
        "kernel_ref": kernel_ref,
        "ablations": list(ordered),
        "kernel_bytes": len(prompt.encode("utf-8")),
        "slot_index": slot_index,
        "system_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return run_dir
