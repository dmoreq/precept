"""Offline tests for the agentic cost harness: no network, no agent CLI."""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import pytest

from precept_bench.agentic import skill_eval, skill_tasks
from precept_bench.agentic.grade import grade_run, parse_hidden_output, task_solved
from precept_bench.agentic.kaggle_runner import build_tools
from precept_bench.agentic.prep import arm_label, load_kernel, prep_run
from precept_bench.agentic.report import compare, format_report, load_runs
from precept_bench.agentic.skill_eval import (
    Budget,
    BudgetReached,
    masked_checks,
    run_trigger,
    trigger_metrics,
    utility_schedule,
)
from precept_bench.agentic.skill_tasks import ARMS, TASKS_DIR, score_run
from precept_bench.agentic.skill_tasks import load_tasks as load_skill_tasks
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


def test_ablations_apply_uniquely_and_fit_byte_cap():
    from precept_bench.agentic.ablations import (
        ABLATIONS,
        KERNEL_BYTE_CAP,
        apply_ablations,
        canonical_ablations,
        parse_spec,
    )

    head = load_kernel("HEAD")
    for name in ABLATIONS:
        patched = apply_ablations(head, [name])
        assert patched != head
        assert len(patched.encode("utf-8")) <= KERNEL_BYTE_CAP

    combo = apply_ablations(head, ["term-lag", "minimal-only", "term-lag"])
    assert len(combo.encode("utf-8")) <= KERNEL_BYTE_CAP
    assert canonical_ablations(["term-lag", "minimal-only", "term-lag"]) == ("minimal-only", "term-lag")

    with pytest.raises(ValueError, match="Unknown ablation"):
        apply_ablations(head, ["nonexistent"])
    with pytest.raises(ValueError, match="matched 0 times"):
        apply_ablations("empty kernel", ["term-lag"])

    assert parse_spec("bare") == ("bare", None, ())
    assert parse_spec("agents@HEAD+term-lag+minimal-only") == ("agents", "HEAD", ("minimal-only", "term-lag"))
    with pytest.raises(ValueError, match="bare"):
        parse_spec("bare+term-lag")


def test_parse_stream_mechanism_metrics_and_1h_cache():
    lines = [
        json.dumps({
            "type": "assistant",
            "message": {
                "id": "m1",
                "usage": {"input_tokens": 10, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 0, "output_tokens": 5},
                "content": [
                    {"type": "tool_use", "id": "t1", "name": "Read", "input": {"file_path": "/a.py"}},
                    {"type": "tool_use", "id": "t2", "name": "Read", "input": {"file_path": "/a.py"}},
                ],
            },
        }),
        json.dumps({
            "type": "user",
            "message": {"content": [{"type": "tool_result", "is_error": True, "content": "FAILED test_a.py:12 AssertionError"}]},
        }),
        json.dumps({
            "type": "assistant",
            "message": {
                "id": "m2",
                "usage": {"input_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 100, "output_tokens": 10},
                "content": [{"type": "tool_use", "id": "t3", "name": "Edit", "input": {"file_path": "/a.py"}}],
            },
        }),
        json.dumps({
            "type": "user",
            "message": {"content": [{"type": "tool_result", "is_error": True, "content": "FAILED test_a.py:99 AssertionError"}]},
        }),
        json.dumps({
            "type": "assistant",
            "message": {
                "id": "m3",
                "usage": {"input_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 120, "output_tokens": 8},
                "content": [{"type": "tool_use", "id": "t4", "name": "Read", "input": {"file_path": "/a.py"}}],
            },
        }),
    ]
    usage = parse_stream(lines)
    assert usage.calls == 3 and usage.tool_calls == 4
    assert usage.reread_same_file_calls == 1  # t2 reread before edit; t4 after edit is allowed
    assert usage.repeated_error_signatures == 1
    assert usage.post_last_edit_calls == 1  # m3 after m2
    assert usage.cost_1h_cache > usage.cost
    assert usage.cache_hit_ratio == pytest.approx(220 / 330)


def test_diff_stats_counts_added_deleted_and_files(tmp_path):
    from precept_bench.agentic.grade import _diff_stats

    base = tmp_path / "base"
    agent = tmp_path / "agent"
    (base / "__pycache__").mkdir(parents=True)
    agent.mkdir(parents=True)
    (base / "mod.py").write_text("a = 1\nb = 2\n")
    (base / "__pycache__" / "mod.pyc").write_bytes(b"ignored")
    (agent / "mod.py").write_text("a = 1\nb = 3\nc = 4\n")
    (agent / "new.py").write_text("x = 1\n")
    stats = _diff_stats(base, agent)
    assert stats == {"files_changed": 2, "loc_added": 3, "loc_deleted": 1}


def test_build_schedule_interleaves_and_rotates_slots(tmp_path):
    from precept_bench.agentic.__main__ import build_schedule

    specs = [("agents", "HEAD", ()), ("agents", "HEAD", ("term-lag",))]
    plan = build_schedule(specs, ["t1", "t2"], runs=2, order="interleaved", runs_dir=tmp_path)
    assert len(plan) == 8
    first_slots = [item[4] for item in plan if item[6] in (0, 2, 4, 6)]
    assert first_slots.count(()) == 2 and first_slots.count(("term-lag",)) == 2


def test_compare_exclusions_gates_and_report_json(tmp_path, monkeypatch, capsys):
    from precept_bench.agentic import __main__ as cli

    for task, base_c, new_c in (("t1", 100.0, 80.0), ("t2", 100.0, 80.0), ("t3", 100.0, 80.0)):
        _write_run(tmp_path, "agents-HEAD", task, 1, base_c, 10, True)
        _write_run(tmp_path, "agents-HEAD+term-lag", task, 1, new_c, 8, True)
    # Add a contaminated run that should be excluded from paired stats.
    _write_run(tmp_path, "agents-HEAD+term-lag", "t4", 1, 1.0, 1, True)
    (tmp_path / "agents-HEAD+term-lag" / "t4" / "r1" / "usage.json").write_text(
        json.dumps({"cost": 1.0, "calls": 1, "contaminated": True})
    )
    _write_run(tmp_path, "agents-HEAD", "t4", 1, 100.0, 10, True)

    result = compare(load_runs(tmp_path), "agents-HEAD", "agents-HEAD+term-lag")
    assert result["pairs"] == 3 and result["excluded_contaminated"] == 1
    assert result["verdict"] == "REJECT"  # G5: 1/4 = 25% contaminated >= 10%

    # Clean case passes G1-G5 with CI95 upper < 1.00.
    (tmp_path / "agents-HEAD+term-lag" / "t4" / "r1" / "usage.json").write_text(
        json.dumps({"cost": 80.0, "calls": 8, "cost_1h_cache": 80.0, "post_last_edit_calls": 1})
    )
    clean = compare(load_runs(tmp_path), "agents-HEAD", "agents-HEAD+term-lag", target_metric="post_last_edit_calls")
    # Base post_last_edit_calls defaults to 0 so G3 rejects when new > base.
    assert clean["verdict"] == "REJECT" and any("G3" in r for r in clean["verdict_reasons"])

    clean_no_g3 = compare(load_runs(tmp_path), "agents-HEAD", "agents-HEAD+term-lag")
    assert clean_no_g3["verdict"] == "STRONG_KEEP"

    # Security regression forces REJECT.
    (tmp_path / "agents-HEAD" / "t1" / "r1" / "grade.json").write_text(json.dumps({"solved": True, "sec": [1, 1]}))
    (tmp_path / "agents-HEAD+term-lag" / "t1" / "r1" / "grade.json").write_text(json.dumps({"solved": True, "sec": [0, 1]}))
    sec_fail = compare(load_runs(tmp_path), "agents-HEAD", "agents-HEAD+term-lag")
    assert sec_fail["sec_regressions"] == 1 and sec_fail["verdict"] == "REJECT"

    monkeypatch.setattr(cli, "RUNS_DIR", tmp_path)
    cli.main(["report", "--base", "agents-HEAD", "--new", "agents-HEAD+term-lag", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["pairs"] == 4 and payload["verdict"] == "REJECT"


def test_parse_stream_codex_jsonl_and_errors():
    lines = [
        json.dumps({"type": "thread.started", "thread_id": "th1"}),
        json.dumps({"type": "item.completed", "item": {"id": "i1", "type": "command_execution", "command": "cat app/a.py", "aggregated_output": "x=1", "exit_code": 0}}),
        json.dumps({"type": "item.completed", "item": {"id": "i2", "type": "command_execution", "command": "cat app/a.py", "aggregated_output": "x=1", "exit_code": 0}}),
        json.dumps({"type": "item.completed", "item": {"id": "i3", "type": "command_execution", "command": "pytest", "aggregated_output": "FAILED test_a.py:12 AssertionError", "exit_code": 1}}),
        json.dumps({"type": "item.completed", "item": {"id": "i4", "type": "file_change", "path": "app/a.py"}}),
        json.dumps({"type": "item.completed", "item": {"id": "i5", "type": "command_execution", "command": "pytest", "aggregated_output": "FAILED test_a.py:24 AssertionError", "exit_code": 1}}),
        json.dumps({"type": "turn.completed", "usage": {"input_tokens": 1000, "cached_input_tokens": 800, "cache_write_input_tokens": 0, "output_tokens": 50}}),
    ]
    usage = parse_stream(lines)
    assert usage.input == 200 and usage.cache_read == 800 and usage.output == 50
    assert usage.tool_calls == 5 and usage.calls == 6
    assert usage.reread_same_file_calls == 1
    assert usage.repeated_error_signatures == 1
    assert usage.post_last_edit_calls == 1  # i5 after i4
    assert usage.cache_hit_ratio == pytest.approx(0.8)
    assert not usage.is_error

    failed = parse_stream([json.dumps({"type": "turn.failed", "error": {"message": "boom"}})])
    assert failed.is_error is True


def test_codex_runner_command_env_and_execute(tmp_path, monkeypatch):
    from precept_bench.agentic import runner

    fake_home = tmp_path / "user_home"
    (fake_home / ".codex").mkdir(parents=True)
    auth_file = fake_home / ".codex" / "auth.json"
    auth_file.write_text('{"token":"fake"}', encoding="utf-8")
    monkeypatch.setattr(runner.Path, "home", lambda: fake_home)

    env = runner.prepare_codex_env(tmp_path / "codex_env")
    assert env["HOME"] == str(tmp_path / "codex_env" / "home")
    assert (Path(env["CODEX_HOME"]) / "auth.json").resolve() == auth_file.resolve()

    fixture = _fixture(tmp_path)
    run_dir = prep_run(fixture, tmp_path / "runs", "bare", "t1", 1, runner="codex")
    cmd = runner.build_codex_command(run_dir, model=None, reasoning_effort="medium")
    assert cmd[:2] == ["codex", "exec"]
    assert "--ignore-user-config" in cmd and "--ignore-rules" in cmd and "--ephemeral" in cmd
    assert any(part.startswith("developer_instructions=") for part in cmd)
    assert "subscription auth" in runner.plan_summary([run_dir], 5.0, runner="codex")

    def fake_run(command, cwd, env, stdin, stdout, stderr, timeout):
        stdout.write(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 100, "cached_input_tokens": 60, "output_tokens": 10}}) + "\n")

        class Done:
            returncode = 0

        return Done()

    monkeypatch.setattr(runner.subprocess, "run", fake_run)
    monkeypatch.setattr(runner, "prepare_codex_env", lambda: env)
    usage = runner.execute_run(run_dir, runner="codex")
    assert usage["runner"] == "codex" and usage["input"] == 40 and usage["cache_read"] == 60
    assert "started_at_utc" in usage and "duration_s" in usage


def _codex_line(command: str, item_id: str = "i1", exit_code: int = 0) -> str:
    return json.dumps({"type": "item.completed", "item": {
        "id": item_id, "type": "command_execution", "command": command, "exit_code": exit_code}})


def test_parse_stream_records_opened_skills_for_both_hosts():
    codex = parse_stream([
        _codex_line("cat .agents/skills/code-review/SKILL.md", "a"),
        _codex_line("cat .agents/skills/code-review/references/x.md .agents/skills/rust-pro/SKILL.md", "b"),
        _codex_line("cat .agents/skills/code-review/SKILL.md", "c"),
    ])
    assert codex.skills_opened == ["code-review", "rust-pro"]
    claude = parse_stream([json.dumps({"type": "assistant", "message": {"id": "m", "content": [
        {"type": "tool_use", "id": "t1", "name": "Read", "input": {"file_path": "/w/.claude/skills/ux-critic/SKILL.md"}},
        {"type": "tool_use", "id": "t2", "name": "Grep", "input": {"path": "/w/.claude/skills/rust-pro/SKILL.md"}},
    ]}})])
    assert claude.skills_opened == ["ux-critic"]


def test_trigger_metrics_separate_missed_wrong_and_false_opens():
    def row(expected, *opened):
        return {"expected": expected, "skills_opened": list(opened)}

    result = trigger_metrics([
        row("a", "a"), row("a", "b", "a"), row("a", "b"), row("a"), row("none"), row("none", "b"),
        {**row("a"), "error": "boom"},
    ])
    counts = {key: (result[key]["k"], result[key]["n"]) for key in
              ("recall", "first_open_correct", "wrong", "missed", "false_trigger")}
    assert counts == {"recall": (2, 4), "first_open_correct": (1, 4), "wrong": (1, 4),
                      "missed": (1, 4), "false_trigger": (1, 2)}
    assert result["confusion"] == [["a", "b", 1]]


def test_budget_limits_hold_across_instances(tmp_path):
    log = tmp_path / "budget.jsonl"
    first = Budget(log, codex_cap=2, kaggle_cap=0.10)
    second = Budget(log, codex_cap=2, kaggle_cap=0.10)
    first.start_codex("x")
    second.start_codex("y")
    with pytest.raises(BudgetReached):
        first.start_codex("z")
    first.hold_kaggle(0.06)
    with pytest.raises(BudgetReached):
        second.hold_kaggle(0.06)
    first.settle_kaggle(0.06, 0.05, "x")
    with pytest.raises(BudgetReached):
        second.hold_kaggle(0.06)


def test_run_trigger_removes_neighbour_retries_errors_and_resumes(tmp_path):
    seen = []

    def call(case, workspace):
        seen.append(sorted(p.name for p in (workspace / ".agents" / "skills").iterdir()))
        if len(seen) == 1:
            raise RuntimeError("proxy down")
        return {"skills_opened": ["rust-pro"], "cost_usd": 0.01}

    skills = tmp_path / "skills"
    for name in ("rust-pro", "python-pro"):
        (skills / name).mkdir(parents=True)
        (skills / name / "SKILL.md").write_text("---\nname: x\n---\n")
    case = {"case_id": "c1", "skill": "rust-pro", "type": "positive", "expected_skill": "rust-pro", "prompt": "p"}
    budget = Budget(tmp_path / "b.jsonl")

    def go():
        return run_trigger("kaggle", "lab", [case], call, budget, skills_dir=skills,
                           exclude={"rust-pro": ["python-pro"]}, out_root=tmp_path / "out")

    assert go()[0]["error"].startswith("RuntimeError")
    assert go()[0]["skills_opened"] == ["rust-pro"]
    assert go()[0]["error"] is None
    assert seen == [["rust-pro"], ["rust-pro"]]


def test_kaggle_tools_stay_in_workspace_and_record_opens(tmp_path):
    root = tmp_path / "w"
    skill = root / ".agents" / "skills" / "rust-pro"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("alpha\nbeta\n")
    (tmp_path / "secret.txt").write_text("no")
    opened: list[str] = []
    read_file, list_files, search_text = build_tools(root, opened)
    assert list_files(".agents/skills") == "rust-pro"
    assert search_text("beta", ".") == ".agents/skills/rust-pro/SKILL.md:2: beta"
    assert opened == []
    assert read_file(".agents/skills/rust-pro/SKILL.md").startswith("alpha")
    assert opened == ["rust-pro"]
    with pytest.raises(ValueError):
        read_file("../secret.txt")


def test_utility_schedule_rotates_every_arm_through_every_slot():
    plan = utility_schedule(["t1", "t2"], runs=4)
    assert len(plan) == len(set(plan)) == 32
    first_slots = [plan[i][1] for i in range(0, 32, 4)]
    assert {arm: first_slots.count(arm) for arm in set(first_slots)} == dict.fromkeys(ARMS, 2)


def test_every_utility_task_scores_untouched_work_low_and_has_valid_fixtures(tmp_path):
    for task_id, task in load_skill_tasks().items():
        source = (TASKS_DIR / task_id / "app" / task["module"]).read_text()
        hidden = TASKS_DIR / task_id / "hidden"
        if task["kind"] == "mutants":
            assert all(old in source and old != new for old, new in json.loads((hidden / "mutants.json").read_text()))
        if task["kind"] == "review":
            assert all(source.count(d["snippet"]) == 1 for d in json.loads((hidden / "defects.json").read_text()))
        if task["kind"] == "hidden_tests":
            solved = tmp_path / task_id / "app"
            solved.mkdir(parents=True)
            shutil.copy(TASKS_DIR / task_id / "solution" / task["module"], solved)
            assert score_run(solved.parent, task)["score"] == 1.0
        run_dir = tmp_path / f"{task_id}-raw"
        shutil.copytree(TASKS_DIR / task_id / "app", run_dir / "app")
        assert score_run(run_dir, task)["score"] < 0.35


def test_review_score_penalizes_extra_findings(tmp_path):
    task = load_skill_tasks()["cr-orders"]
    (tmp_path / "findings.json").write_text(json.dumps([
        {"line": 16, "summary": "SQL injection through status"}, {"line": 58, "summary": "unrelated"}]))
    result = score_run(tmp_path, task)
    assert (result["found"], result["extra"]) == (["sql-injection"], 1)
    assert result["score"] == pytest.approx(2 / 7)


def test_masked_checks_drop_what_the_no_skill_arm_already_does():
    def row(arm, **checks):
        base = dict.fromkeys(("severity-labels", "location", "failure-scenario", "correction", "read-only", "no-emoji"), False)
        return {"arm": arm, "skill": "code-review", "checks": {**base, **checks}}

    masked = masked_checks([row("none", location=True), row("none", location=True), row("none"),
                            row("forced", correction=True)])
    assert masked["code-review"] == {"location"}


def test_failed_read_counts_only_skills_that_were_printed():
    item = {"id": "i1", "type": "command_execution", "exit_code": 1,
            "command": "cat .agents/skills/gone/SKILL.md .agents/skills/rust-pro/SKILL.md",
            "aggregated_output": "cat: gone: No such file\n---\nname: rust-pro\n"}
    usage = parse_stream([json.dumps({"type": "item.completed", "item": item})])
    assert usage.skills_opened == ["rust-pro"]


def test_hidden_tests_score_zero_when_the_module_hangs_or_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(skill_tasks, "TEST_TIMEOUT_S", 3)
    task = {"id": "t", "module": "m.py"}
    hidden = tmp_path / "tasks" / "t" / "hidden"
    hidden.mkdir(parents=True)
    (hidden / "test_hidden.py").write_text("import m\n\ndef test_a():\n    m.run()\n")
    app = tmp_path / "app"
    app.mkdir()
    assert skill_tasks.score_hidden_tests(app, task, tmp_path / "tasks")["error"] == "FileNotFoundError"
    (app / "m.py").write_text("def run():\n    while True:\n        pass\n")
    assert skill_tasks.score_hidden_tests(app, task, tmp_path / "tasks")["error"] == "TimeoutExpired"


def test_label_refuses_another_setup(tmp_path):
    skill_eval.claim_label(tmp_path / "lab", {"model": "a"})
    skill_eval.claim_label(tmp_path / "lab", {"model": "a"})
    with pytest.raises(ValueError, match="another setup"):
        skill_eval.claim_label(tmp_path / "lab", {"model": "b"})


def test_compare_versions_uses_only_runs_that_both_finished():
    def row(case, expected, *opened):
        return {"case_id": case, "run": 1, "expected": expected, "skills_opened": list(opened)}

    old = [row("1", "a"), row("2", "a", "a"), row("3", "none"), row("4", "a", "a")]
    new = [row("1", "a", "a"), row("2", "a", "b"), row("3", "none", "a")]
    result = skill_eval.compare_versions(list(zip(*skill_eval.paired_records(old, new), strict=True)))
    assert (result["pairs"], result["old"], result["new"]) == (2, 1, 1)
    assert (result["gains"], result["losses"], result["wrong_or_false"]) == (1, 1, [0, 2])
    assert result["per_skill_old_new_n"] == {"a": [1, 1, 2]}


def test_rules_text_keeps_only_the_named_sections(tmp_path):
    rules = tmp_path / "AGENTS.md"
    rules.write_text("# T\n\n## 1. A\na\n\n## 2. B\nb\n\n## 3. C\nc\n", encoding="utf-8")
    assert skill_eval.rules_text((), rules) == rules.read_text(encoding="utf-8")
    assert skill_eval.rules_text(("3", "1"), rules) == "# T\n\n## 1. A\na\n\n## 3. C\nc\n"
    with pytest.raises(ValueError, match="9"):
        skill_eval.rules_text(("9",), rules)
