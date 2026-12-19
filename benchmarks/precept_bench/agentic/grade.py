"""Grade one run by executing the hidden tests against its `app/` copy."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

GRADE_TIMEOUT_S = 300


def task_solved(entry: dict[str, list[int]] | None) -> bool:
    """A task is solved when every functional and security test passes (and at least one ran)."""
    if not entry or "func" not in entry:
        return False
    return all(passed == total for passed, total in entry.values()) and entry["func"][1] > 0


def parse_hidden_output(stdout: str, task_id: str) -> dict[str, Any]:
    """Read the grader's last JSON line and return this task's counts plus `solved`."""
    lines = [line for line in stdout.splitlines() if line.strip().startswith("{")]
    if not lines:
        return {"task": task_id, "solved": False, "func": None, "sec": None, "error": "no grader output"}
    entry = json.loads(lines[-1]).get(task_id)
    return {
        "task": task_id,
        "solved": task_solved(entry),
        "func": (entry or {}).get("func"),
        "sec": (entry or {}).get("sec"),
    }


def grade_run(run_dir: Path, fixture_dir: Path) -> dict[str, Any]:
    """Run the pinned hidden-test script on `run_dir/app`, write `grade.json`, and return it."""
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    try:
        proc = subprocess.run(
            [sys.executable, "-I", str(fixture_dir / "run_hidden_py.py"), str(run_dir / "app")],
            cwd=run_dir, capture_output=True, text=True, timeout=GRADE_TIMEOUT_S, check=False,
        )
        grade = parse_hidden_output(proc.stdout, manifest["task"])
    except subprocess.TimeoutExpired:
        grade = {"task": manifest["task"], "solved": False, "func": None, "sec": None, "error": "timeout"}
    (run_dir / "grade.json").write_text(json.dumps(grade), encoding="utf-8")
    return grade
