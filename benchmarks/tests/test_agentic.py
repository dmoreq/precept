"""Offline tests for the agentic cost harness: no network, no agent CLI."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from precept_bench.agentic.grade import grade_run, parse_hidden_output, task_solved
from precept_bench.agentic.prep import arm_label, load_kernel, prep_run
from precept_bench.agentic.report import compare, format_report, load_runs
from precept_bench.agentic.usage import DEFAULT_WEIGHTS, parse_stream
from precept_bench.prompts import BARE_SYSTEM_PROMPT


def _assistant(message_id: str, **usage: int) -> str:
    return json.dumps({"type": "assistant", "message": {"id": message_id, "usage": usage}})


def test_parse_stream_counts_each_message_once_and_weights_cost():
    lines = [
        _assistant("m1", input_tokens=10, cache_creation_input_tokens=100, cache_read_input_tokens=0, output_tokens=5),
        _assistant("m1", input_tokens=10, cache_creation_input_tokens=100, cache_read_input_tokens=0, output_tokens=5),
        _assistant("m2", input_tokens=2, cache_creation_input_tokens=0, cache_read_input_tokens=110, output_tokens=20),
        "not json",
        json.dumps({"type": "result", "total_cost_usd": 0.5, "num_turns": 2, "is_error": False}),
    ]
    usage = parse_stream(lines)
    assert usage.calls == 2
    assert (usage.input, usage.cache_write, usage.cache_read, usage.output) == (12, 100, 110, 25)
    expected = 12 * 1.0 + 100 * 1.25 + 110 * 0.1 + 25 * 5.0
    assert usage.cost == pytest.approx(expected)
    assert usage.reported_usd == 0.5 and usage.num_turns == 2 and not usage.is_error
    assert set(DEFAULT_WEIGHTS) == {"input", "cache_write", "cache_read", "output"}


def _fixture(tmp_path: Path) -> Path:
    fixture = tmp_path / "fixture"
    (fixture / "app" / "tests").mkdir(parents=True)
    (fixture / "app" / "tests" / "test_x.py").write_text("def test_x():\n    pass\n")
    (fixture / "tasks.json").write_text(json.dumps([{"id": "t1", "spec": "Add search."}]))
    (fixture / "run_hidden_py.py").write_text(
        'import json\nprint("noise")\nprint(json.dumps({"t1": {"func": [2, 2], "sec": [1, 1]}}))\n'
    )
    return fixture


def test_arm_label_separates_kernels():
    assert arm_label("bare", "v5.0.0") == "bare"
    assert arm_label("agents", None) == "agents-worktree"
    assert arm_label("agents", "feat/x") == "agents-feat_x"
    with pytest.raises(ValueError):
        arm_label("skill", None)


def test_load_kernel_reads_a_git_ref():
    text = load_kernel("HEAD")
    assert text.startswith("# Global Agent Rules")


def test_prep_run_writes_isolated_run(tmp_path):
    fixture = _fixture(tmp_path)
    run_dir = prep_run(fixture, tmp_path / "runs", "bare", "t1", 1)
    assert (run_dir / "app" / "tests" / "test_x.py").exists()
    assert "Add search." in (run_dir / "PROMPT.md").read_text()
    assert (run_dir / "SYSTEM.md").read_text() == BARE_SYSTEM_PROMPT
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert manifest["label"] == "bare" and manifest["task"] == "t1" and len(manifest["system_sha256"]) == 64
    with pytest.raises(KeyError):
        prep_run(fixture, tmp_path / "runs", "bare", "t9", 1)


def test_prep_run_agents_arm_pins_kernel_hash(tmp_path):
    fixture = _fixture(tmp_path)
    one = prep_run(fixture, tmp_path / "runs", "agents", "t1", 1, kernel_ref="HEAD")
    manifest = json.loads((one / "manifest.json").read_text())
    assert manifest["kernel_ref"] == "HEAD" and manifest["label"] == "agents-HEAD"
    assert (one / "SYSTEM.md").read_text().startswith("# Global Agent Rules")


def test_task_solved_and_output_parsing():
    assert task_solved({"func": [2, 2], "sec": [1, 1]})
    assert not task_solved({"func": [1, 2], "sec": [1, 1]})
    assert not task_solved({"func": [2, 2], "sec": [0, 1]})
    assert not task_solved({"func": [0, 0]})
    assert not task_solved(None)
    out = 'noise\n{"t1": {"func": [2, 2], "sec": [1, 1]}, "t2": {"func": [0, 3]}}\n'
    assert parse_hidden_output(out, "t1")["solved"]
    assert not parse_hidden_output(out, "t2")["solved"]
    assert parse_hidden_output("", "t1")["error"] == "no grader output"


def test_grade_run_executes_grader_and_writes_grade(tmp_path):
    fixture = _fixture(tmp_path)
    run_dir = prep_run(fixture, tmp_path / "runs", "bare", "t1", 1)
    grade = grade_run(run_dir, fixture)
    assert grade["solved"] is True
    assert json.loads((run_dir / "grade.json").read_text())["task"] == "t1"


def _write_run(root: Path, label: str, task: str, run: int, cost: float, calls: int, solved: bool) -> None:
    run_dir = root / label / task / f"r{run}"
    run_dir.mkdir(parents=True)
    (run_dir / "manifest.json").write_text(json.dumps({"label": label, "task": task, "run": run}))
    (run_dir / "usage.json").write_text(json.dumps({"cost": cost, "calls": calls}))
    (run_dir / "grade.json").write_text(json.dumps({"solved": solved}))


def test_compare_reports_geometric_cost_ratio(tmp_path):
    for task, base_cost, new_cost in (("t1", 100.0, 50.0), ("t2", 200.0, 100.0), ("t3", 80.0, 40.0)):
        _write_run(tmp_path, "agents-old", task, 1, base_cost, 20, True)
        _write_run(tmp_path, "agents-new", task, 1, new_cost, 12, task != "t3")
    result = compare(load_runs(tmp_path), "agents-old", "agents-new")
    assert result["pairs"] == 3 and result["exploratory"] is True
    assert result["cost_ratio"] == pytest.approx(0.5)
    low, high = result["cost_ratio_ci95"]
    assert math.isclose(low, 0.5) and math.isclose(high, 0.5)
    assert (result["solved_base"], result["solved_new"]) == (3, 2)
    assert result["mean_calls_new"] == 12
    assert "Exploratory" in format_report(result)
    with pytest.raises(ValueError):
        compare(load_runs(tmp_path), "agents-old", "missing")


def test_fixture_lock_is_pinned_and_excludes_reference_solutions():
    from precept_bench.agentic.fixtures import load_lock

    lock = load_lock()
    assert len(lock["commit"]) == 40
    assert "tasks.json" in lock["files"] and "run_hidden_py.py" in lock["files"]
    assert not any(path.startswith("ref/") for path in lock["files"])
    assert all(len(digest) == 64 for digest in lock["files"].values())


def test_fetch_verifies_hashes(tmp_path):
    import hashlib

    from precept_bench.agentic.fixtures import FixtureIntegrityError, fetch_fixtures, verify_fixtures

    lock = tmp_path / "lock.json"
    lock.write_text(json.dumps({
        "repo": "o/r", "commit": "c" * 40, "prefix": "p/",
        "files": {"a/x.txt": hashlib.sha256(b"ok").hexdigest()},
    }))
    dest = tmp_path / "dest"
    assert fetch_fixtures(dest, lock, get=lambda url: b"ok") == 1
    assert (dest / "a" / "x.txt").read_bytes() == b"ok"
    verify_fixtures(dest, lock)
    (dest / "a" / "x.txt").write_bytes(b"changed")
    with pytest.raises(FixtureIntegrityError):
        verify_fixtures(dest, lock)
    with pytest.raises(FixtureIntegrityError):
        fetch_fixtures(tmp_path / "bad", lock, get=lambda url: b"tampered")
    assert not (tmp_path / "bad" / "a" / "x.txt").exists()


def test_runner_command_plan_and_usage_capture(tmp_path, monkeypatch):
    from precept_bench.agentic import runner

    fixture = _fixture(tmp_path)
    run_dir = prep_run(fixture, tmp_path / "runs", "bare", "t1", 1)
    cmd = runner.build_command(run_dir, "some-model", 7, 2.5)
    assert cmd[:3] == ["claude", "--bare", "-p"]
    assert cmd[cmd.index("--max-turns") + 1] == "7" and cmd[cmd.index("--max-budget-usd") + 1] == "2.5"
    assert cmd[cmd.index("--append-system-prompt") + 1] == BARE_SYSTEM_PROMPT
    assert cmd[-len(runner.ALLOWED_TOOLS) - 1:] == ["--allowedTools", *runner.ALLOWED_TOOLS]
    assert "worst-case spend $5.00" in runner.plan_summary([run_dir, run_dir], 2.5)

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError):
        runner.execute_run(run_dir)

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")

    def fake_run(command, cwd, env, stdin, stdout, stderr, timeout):
        stdout.write(_assistant("m1", input_tokens=3, output_tokens=4) + "\n")

        class Done:
            returncode = 0

        return Done()

    monkeypatch.setattr(runner.subprocess, "run", fake_run)
    usage = runner.execute_run(run_dir)
    assert usage["calls"] == 1 and usage["contaminated"] is False
    assert json.loads((run_dir / "usage.json").read_text())["output"] == 4


def test_cli_dry_run_never_executes(tmp_path, monkeypatch, capsys):
    from precept_bench.agentic import __main__ as cli

    monkeypatch.setattr(cli, "verify_fixtures", lambda _: None)
    monkeypatch.setattr(cli, "FIXTURE_DIR", _fixture(tmp_path))
    monkeypatch.setattr(cli, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(cli, "execute_run", lambda *a, **k: pytest.fail("dry run must not execute"))
    cli.main(["run", "--runs", "2", "--budget-usd", "1"])
    out = capsys.readouterr().out
    assert "4 runs planned" in out and "worst-case spend $4.00" in out
    assert not (tmp_path / "runs").exists()
