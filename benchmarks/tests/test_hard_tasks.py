"""The hard tasks: solvable, not solved by the unchanged app, fair, and strict. No test starts an agent."""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from precept_bench.agentic import hosts
from precept_bench.agentic.grade import grade_run, task_solved
from precept_bench.agentic.hosts import HARD_DIR

TASKS = {task["id"]: task for task in json.loads((HARD_DIR / "tasks.json").read_text(encoding="utf-8"))}
WRONG = json.loads((HARD_DIR / "wrong.json").read_text(encoding="utf-8"))


def solved_app(task_id: str, folder: Path) -> Path:
    app = folder / "app"
    shutil.copytree(HARD_DIR / "app", app, ignore=shutil.ignore_patterns("__pycache__"))
    subprocess.run(["git", "apply", str(HARD_DIR / "solutions" / f"{task_id}.patch")], cwd=app, check=True, timeout=20)
    return app


def grade(task_id: str, app: Path, *only: str) -> dict:
    command = [sys.executable, "-I", str(HARD_DIR / "run_hidden_py.py"), str(app), task_id, *only]
    done = subprocess.run(command, cwd=app.parent, capture_output=True, text=True, timeout=120, check=True)
    return json.loads(done.stdout.splitlines()[-1])


@pytest.mark.parametrize("task_id", TASKS)
def test_solution_passes_and_unchanged_app_fails(task_id, tmp_path):
    solved = grade(task_id, solved_app(task_id, tmp_path))
    assert task_solved(solved[task_id]), solved["failed"]
    assert not task_solved(grade(task_id, HARD_DIR / "app")[task_id])


@pytest.mark.parametrize("wrong", WRONG, ids=lambda w: f"{w['task']}-{w['name'].replace(' ', '-')}")
def test_plausible_mistake_is_caught(wrong, tmp_path):
    app = solved_app(wrong["task"], tmp_path)
    source = (app / wrong["file"]).read_text(encoding="utf-8")
    assert source.count(wrong["old"]) == 1
    (app / wrong["file"]).write_text(source.replace(wrong["old"], wrong["new"]), encoding="utf-8")
    failed = grade(wrong["task"], app, wrong["caught_by"].split("[")[0])["failed"]
    assert any(name.startswith(wrong["caught_by"]) for name in failed), failed


@pytest.mark.parametrize("task_id", TASKS)
def test_each_hidden_test_quotes_what_the_agent_can_read(task_id):
    """A hidden test may only check what the task text (`TestTask`) or the project documents (`TestContract`) say."""
    readable = {"TestTask": TASKS[task_id]["spec"],
                "TestContract": (HARD_DIR / "app" / "docs" / "CONTRACTS.md").read_text(encoding="utf-8")}
    tree = ast.parse((HARD_DIR / "hidden" / f"test_{task_id}.py").read_text(encoding="utf-8"))
    quotes = [(group.name, test.name, ast.get_docstring(test) or "-") for group in tree.body if isinstance(group, ast.ClassDef)
              for test in group.body if isinstance(test, ast.FunctionDef) and test.name.startswith("test_")]
    assert {group for group, _, _ in quotes} == set(readable)
    for group, name, quote in quotes:
        assert re.sub(r"\s+", " ", quote) in re.sub(r"\s+", " ", readable[group]), f"{name}: {quote}"


def test_no_agent_starts_when_no_run_is_approved(tmp_path, monkeypatch):
    monkeypatch.setattr(hosts, "execute", lambda *_: pytest.fail("must not run"))
    study = replace(hosts.STUDIES["hard-pilot"], out_root=tmp_path / "out", run_cap=0)
    assert hosts.run_host("codex", list(TASKS), study, tmp_path / "work") == "codex: 0/0 runs used"
    project = tmp_path / "work" / hosts.HOSTS["codex"].folder / "a0" / "h1" / "1" / "project"
    assert {path.name for path in project.iterdir()} == {".git", "app"}
    assert not any(path.name in ("hidden", "solutions", "wrong.json") for path in project.rglob("*"))


def test_grade_run_counts_an_unchanged_app_as_unsolved(tmp_path):
    shutil.copytree(HARD_DIR / "app", tmp_path / "app")
    (tmp_path / "manifest.json").write_text('{"task": "h4"}', encoding="utf-8")
    result = grade_run(tmp_path, HARD_DIR)
    assert result["solved"] is False and result["func"] == [0, 6]
