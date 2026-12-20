"""Grade one run by executing the hidden tests against its `app/` copy."""

from __future__ import annotations

import difflib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

GRADE_TIMEOUT_S = 300
_IGNORED_PARTS = frozenset({"__pycache__", ".pytest_cache"})


def _app_files(root: Path) -> dict[str, Path]:
    if not root.is_dir():
        return {}
    found: dict[str, Path] = {}
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix == ".pyc":
            continue
        rel = path.relative_to(root)
        if any(part in _IGNORED_PARTS for part in rel.parts):
            continue
        found[rel.as_posix()] = path
    return found


def _read_lines(path: Path | None) -> list[str] | None:
    if path is None:
        return []
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None


def _diff_stats(base_app: Path, agent_app: Path) -> dict[str, int]:
    """Compute changed-file and added/deleted line counts with stdlib difflib."""
    base_files = _app_files(base_app)
    agent_files = _app_files(agent_app)
    files_changed = 0
    loc_added = 0
    loc_deleted = 0
    for rel in sorted(set(base_files) | set(agent_files)):
        old_lines = _read_lines(base_files.get(rel))
        new_lines = _read_lines(agent_files.get(rel))
        if old_lines is None or new_lines is None or old_lines == new_lines:
            continue
        files_changed += 1
        for line in difflib.unified_diff(old_lines, new_lines, lineterm="", n=0):
            if line.startswith("+") and not line.startswith("+++"):
                loc_added += 1
            elif line.startswith("-") and not line.startswith("---"):
                loc_deleted += 1
    return {"files_changed": files_changed, "loc_added": loc_added, "loc_deleted": loc_deleted}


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
    grade.update(_diff_stats(fixture_dir / "app", run_dir / "app"))
    (run_dir / "grade.json").write_text(json.dumps(grade), encoding="utf-8")
    return grade
