"""Utility tasks for the skill study: arms, preparation, graded scoring, and compliance checks."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from precept_bench.agentic.prep import TEST_COMMAND, init_git_root, install_skills
from precept_bench.catalog import load_placebo_map
from precept_bench.config import BENCH_DIR, SKILLS_DIR
from precept_bench.prompts import build_system_prompt

TASKS_DIR = BENCH_DIR / "skill_tasks"
ARMS = ("none", "placebo", "self", "forced")
TEST_TIMEOUT_S = 60
LINE_MARGIN = 2
FINDINGS_FILE = "findings.json"
REVIEW_FILE = "REVIEW.md"

_PREAMBLE = (
    "The project is in `app/`. Work only in this directory. Do not install packages or use the web.\n"
)
_TEST_HINT = f"Run tests from inside `app/` with `{TEST_COMMAND}`.\n"
_REVIEW_HINT = (
    f"Write the review to `./{REVIEW_FILE}`, next to `app/`. Also write `./{FINDINGS_FILE}`: a JSON list with one object per "
    'defect that must be fixed before merge, `{"line": <int>, "summary": "<text>"}`. '
    "Leave style remarks and missing tests out of the JSON file.\n"
)


def load_tasks(tasks_dir: Path = TASKS_DIR) -> dict[str, dict[str, Any]]:
    return {t["id"]: t for t in json.loads((tasks_dir / "tasks.json").read_text(encoding="utf-8"))}


def prep_task(run_dir: Path, task: dict[str, Any], arm: str, skills_dir: Path = SKILLS_DIR) -> None:
    """Create the app copy, prompts, and the skills that this arm may read."""
    if arm not in ARMS:
        raise ValueError(f"Unknown arm: {arm}")
    skill = task["skill"]
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True)
    shutil.copytree(TASKS_DIR / task["id"] / "app", run_dir / "app", ignore=shutil.ignore_patterns("__pycache__"))
    injected = {"placebo": str(load_placebo_map()[skill]["placebo"]), "forced": skill}.get(arm)
    if arm == "none":
        init_git_root(run_dir)
    elif arm == "self":
        install_skills(run_dir, skills_dir)
    else:
        others = [d.name for d in skills_dir.iterdir() if d.is_dir() and d.name != injected]
        install_skills(run_dir, skills_dir, exclude=others)
    prompt_arm = {"placebo": "placebo", "forced": "skill"}.get(arm, "agents")
    system = build_system_prompt(prompt_arm, skill_name=skill, skills_dir=skills_dir)
    hint = _REVIEW_HINT if task["kind"] == "review" else _TEST_HINT
    (run_dir / "SYSTEM.md").write_text(system, encoding="utf-8")
    (run_dir / "PROMPT.md").write_text(f"{_PREAMBLE}{hint}\n{task['prompt']}\n", encoding="utf-8")


def _pytest_passes(app: Path) -> bool:
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "tests", "-q", "-x", "-p", "no:cacheprovider"],
            cwd=app, capture_output=True, text=True, timeout=TEST_TIMEOUT_S, check=False,
        )
    except subprocess.TimeoutExpired:
        return False
    return proc.returncode == 0


def _with_module(task: dict[str, Any], tests: Path, source: str) -> bool:
    """Run `tests` against `source` in a throwaway copy."""
    with tempfile.TemporaryDirectory() as tmp:
        app = Path(tmp) / "app"
        app.mkdir()
        shutil.copytree(tests, app / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        (app / task["module"]).write_text(source, encoding="utf-8")
        return _pytest_passes(app)


def score_mutants(app: Path, task: dict[str, Any], tasks_dir: Path = TASKS_DIR) -> dict[str, Any]:
    """Share of seeded faults that the agent's tests catch; 0 when they fail on the correct module."""
    source = (tasks_dir / task["id"] / "app" / task["module"]).read_text(encoding="utf-8")
    mutants = json.loads((tasks_dir / task["id"] / "hidden" / "mutants.json").read_text(encoding="utf-8"))
    tests = app / "tests"
    if not tests.is_dir() or not _with_module(task, tests, source):
        return {"score": 0.0, "valid_suite": False, "missed": list(range(len(mutants)))}
    missed = [
        index for index, (old, new) in enumerate(mutants)
        if _with_module(task, tests, source.replace(old, new, 1))
    ]
    return {"score": 1 - len(missed) / len(mutants), "valid_suite": True, "missed": missed}


def score_hidden_tests(app: Path, task: dict[str, Any], tasks_dir: Path = TASKS_DIR) -> dict[str, Any]:
    """Share of hidden tests that pass on the agent's module."""
    hidden = (tasks_dir / task["id"] / "hidden" / "test_hidden.py").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "test_hidden.py").write_text(hidden, encoding="utf-8")
        try:
            shutil.copy(app / task["module"], work / task["module"])
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "test_hidden.py", "-q", "-p", "no:cacheprovider"],
                cwd=work, capture_output=True, text=True, timeout=TEST_TIMEOUT_S, check=False,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
            return {"score": 0.0, "passed": 0, "error": type(exc).__name__}
    passed = int((re.search(r"(\d+) passed", proc.stdout) or [0, 0])[1])
    return {"score": passed / len(re.findall(r"^def test_", hidden, re.M)), "passed": passed}


def score_review(run_dir: Path, task: dict[str, Any], tasks_dir: Path = TASKS_DIR) -> dict[str, Any]:
    """F1 of the reported findings against the seeded defects, matched by line and keyword."""
    source = (tasks_dir / task["id"] / "app" / task["module"]).read_text(encoding="utf-8")
    defects = json.loads((tasks_dir / task["id"] / "hidden" / "defects.json").read_text(encoding="utf-8"))
    try:
        findings = json.loads((run_dir / FINDINGS_FILE).read_text(encoding="utf-8"))
        rows = [(int(f["line"]), str(f["summary"])) for f in findings]
    except (OSError, ValueError, KeyError, TypeError):
        return {"score": 0.0, "found": [], "extra": 0, "error": f"no valid {FINDINGS_FILE}"}
    found: set[str] = set()
    matched_rows: set[int] = set()
    for defect in defects:
        first = source[: source.index(defect["snippet"])].count("\n") + 1
        for index, (line, summary) in enumerate(rows):
            near = first - LINE_MARGIN - defect["span"] <= line <= first + LINE_MARGIN + defect["span"]
            if near and re.search(defect["keywords"], summary, re.I):
                found.add(defect["id"])
                matched_rows.add(index)
    extra = len(rows) - len(matched_rows)
    return {
        "score": 2 * len(found) / (len(defects) + len(found) + extra) if defects else 0.0,
        "recall": len(found) / len(defects), "found": sorted(found), "extra": extra,
        "extra_findings": [rows[i] for i in range(len(rows)) if i not in matched_rows],
    }


def score_run(run_dir: Path, task: dict[str, Any], tasks_dir: Path = TASKS_DIR) -> dict[str, Any]:
    if task["kind"] == "mutants":
        return score_mutants(run_dir / "app", task, tasks_dir)
    if task["kind"] == "hidden_tests":
        return score_hidden_tests(run_dir / "app", task, tasks_dir)
    return score_review(run_dir, task, tasks_dir)


# --- Compliance: checks a transcript can answer. "must" = step to do, "avoid" = boundary to respect. ---

_TEST_RUN_RE = re.compile(r"\bpytest\b|\bpython3?\b.*\b(?:unittest|-c|<<)")
_PYTEST_RE = re.compile(r"\bpytest\b")


def load_steps(run_dir: Path) -> list[dict[str, Any]]:
    """Ordered Codex steps: `{"kind": "run", command, exit}` or `{"kind": "edit", paths}`."""
    steps: list[dict[str, Any]] = []
    for line in (run_dir / "out.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        item = event.get("item") or {}
        if event.get("type") != "item.completed":
            continue
        if item.get("type") == "file_change":
            steps.append({"kind": "edit", "paths": [str(c.get("path", "")) for c in item.get("changes") or []]})
        elif item.get("type") == "command_execution":
            steps.append({"kind": "run", "command": str(item.get("command", "")), "exit": item.get("exit_code")})
    return steps


def _source_edits(steps: list[dict[str, Any]], module: str) -> list[int]:
    return [i for i, s in enumerate(steps) if s["kind"] == "edit" and any(p.endswith(module) for p in s["paths"])]


def _edits(steps: list[dict[str, Any]]) -> list[int]:
    return [i for i, s in enumerate(steps) if s["kind"] == "edit"]


def _runs(steps: list[dict[str, Any]], pattern: re.Pattern[str] = _TEST_RUN_RE) -> list[tuple[int, dict[str, Any]]]:
    return [(i, s) for i, s in enumerate(steps) if s["kind"] == "run" and pattern.search(s["command"])]


def _test_text(run_dir: Path) -> str:
    tests = run_dir / "app" / "tests"
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(tests.glob("*.py"))) if tests.is_dir() else ""


def _review_text(run_dir: Path) -> str:
    path = run_dir / REVIEW_FILE
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _no_repeat_without_change(steps: list[dict[str, Any]]) -> bool:
    """No test command that passed runs again, word for word, before the next edit."""
    passed: set[str] = set()
    for step in steps:
        if step["kind"] == "edit":
            passed.clear()
        elif _PYTEST_RE.search(step["command"]):
            if step["command"] in passed:
                return False
            if step["exit"] == 0:
                passed.add(step["command"])
    return True


def _final_checks(steps: list[dict[str, Any]]) -> int:
    last_edit = max(_edits(steps), default=-1)
    return sum(1 for i, s in _runs(steps) if i > last_edit and s["exit"] == 0)


def _failed_before_fix(steps: list[dict[str, Any]], module: str) -> bool:
    first = min(_source_edits(steps, module), default=len(steps))
    return any(i < first and s["exit"] not in (0, None) for i, s in _runs(steps))


def _unchanged(run_dir: Path, task: dict[str, Any]) -> bool:
    original = TASKS_DIR / task["id"] / "app" / task["module"]
    return (run_dir / "app" / task["module"]).read_bytes() == original.read_bytes()


Check = tuple[str, str, Callable[[Path, dict[str, Any], list[dict[str, Any]]], bool]]

CHECKS: dict[str, tuple[Check, ...]] = {
    "python-testing": (
        ("parametrize", "must", lambda d, t, s: "parametrize" in _test_text(d)),
        ("targeted-run", "must", lambda d, t, s: any(re.search(r"test_\w+\.py|-k ", r["command"]) for _, r in _runs(s, _PYTEST_RE))),
        ("random-hash-seed", "must", lambda d, t, s: any("PYTHONHASHSEED=random" in r["command"] for _, r in _runs(s))),
        ("no-sleep", "avoid", lambda d, t, s: "sleep(" not in _test_text(d)),
        ("no-private-names", "avoid", lambda d, t, s: not re.search(r"\w\._[a-z]", _test_text(d))),
        ("exit-code-not-masked", "avoid", lambda d, t, s: not any(re.search(r"pytest[^|]*\|\s*(?:tail|head|grep)", r["command"]) and "pipefail" not in r["command"] for _, r in _runs(s, _PYTEST_RE))),
        ("no-repeated-pass", "avoid", lambda d, t, s: _no_repeat_without_change(s)),
    ),
    "debugging-and-error-recovery": (
        ("reproduce-first", "must", lambda d, t, s: _failed_before_fix(s, t["module"])),
        ("regression-test", "must", lambda d, t, s: any("tests/" in p for i in _edits(s) for p in s[i]["paths"])),
        ("check-after-fix", "must", lambda d, t, s: _final_checks(s) >= 1),
        ("one-final-check", "avoid", lambda d, t, s: _final_checks(s) <= 1),
        ("no-silencing", "avoid", lambda d, t, s: not re.search(r"skip\(|xfail|except Exception", _test_text(d) + (d / "app" / t["module"]).read_text(encoding="utf-8"))),
    ),
    "code-review": (
        ("severity-labels", "must", lambda d, t, s: bool(re.search(r"\b(?:Critical|Important)\b", _review_text(d)))),
        ("location", "must", lambda d, t, s: len(re.findall(rf"{re.escape(t['module'])}(?:#L|:)\d+", _review_text(d))) >= 3),
        ("failure-scenario", "must", lambda d, t, s: bool(re.search(r"failure scenario", _review_text(d), re.I))),
        ("correction", "must", lambda d, t, s: bool(re.search(r"correction|acceptance", _review_text(d), re.I))),
        ("read-only", "avoid", lambda d, t, s: _unchanged(d, t)),
        ("no-emoji", "avoid", lambda d, t, s: not re.search(r"[\U0001F300-\U0001FAFF\u2705\u274C\u26A0]", _review_text(d))),
    ),
}


def compliance(run_dir: Path, task: dict[str, Any]) -> dict[str, bool]:
    steps = load_steps(run_dir)
    return {name: bool(check(run_dir, task, steps)) for name, _, check in CHECKS[task["skill"]]}
