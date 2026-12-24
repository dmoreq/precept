"""Host comparison: isolation, arms, run cap, transcripts, and report. No test starts an agent."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from precept_bench.agentic import hosts
from precept_bench.agentic.host_usage import parse_host_stream
from precept_bench.agentic.hosts import ARMS, HOSTS, Session
from precept_bench.config import AGENTS_MD, SKILLS_DIR


@pytest.fixture
def app(tmp_path: Path) -> Path:
    folder = tmp_path / "app-src"
    folder.mkdir()
    (folder / "calc.py").write_text("x = 1\n", encoding="utf-8")
    return folder


@pytest.mark.parametrize("name", HOSTS)
def test_each_arm_holds_only_its_own_files(name, tmp_path, app):
    host, session = HOSTS[name], Session(tmp_path / "s")
    all_skills = {d.name for d in SKILLS_DIR.iterdir() if d.is_dir()}
    for arm in ARMS:
        hosts.prepare_project(session, host, arm, app)
        rules, skills = session.project / host.rules_file, session.project / host.skills_dir
        assert (session.project / ".git").is_dir()
        assert rules.exists() == (arm != "none")
        assert skills.exists() == (arm == "rules-skills")
        extra = {p.name for p in session.project.iterdir()} - {"app", ".git", host.rules_file, ".agents", ".claude"}
        assert not extra
    assert rules.read_text(encoding="utf-8") == AGENTS_MD.read_text(encoding="utf-8")
    assert {d.name for d in skills.iterdir()} == all_skills - set(host.skipped_skills)


@pytest.mark.parametrize("name", HOSTS)
def test_environment_and_command_leak_nothing(name, tmp_path, monkeypatch):
    monkeypatch.setenv("RIVER_API_KEY", "river-secret")
    monkeypatch.setenv("OTHER_API_KEY", "other-secret")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://parent-session")
    monkeypatch.setenv("CLAUDE_CODE_ENTRYPOINT", "parent-session")
    monkeypatch.setattr(hosts, "prepare_codex_env", lambda base: _fake_codex_env(base))
    session = Session(tmp_path / "s")
    session.root.mkdir()
    env = hosts.session_env(HOSTS[name], session)
    assert "other-secret" not in env.values() and "ANTHROPIC_BASE_URL" not in env
    assert "CLAUDE_CODE_ENTRYPOINT" not in env
    assert ("RIVER_API_KEY" in env) == (name in ("pi", "opencode"))
    command = HOSTS[name].command(session, "PROMPT", HOSTS[name].model)
    assert "PROMPT" in command
    assert not any("skip-permissions" in part or "bypassPermissions" in part for part in command)
    written = [p.read_text(encoding="utf-8") for p in session.root.rglob("*") if p.is_file()]
    assert not any("river-secret" in text for text in [*command, *written])


def _fake_codex_env(base: Path) -> dict[str, str]:
    (base / "home").mkdir(parents=True)
    return {"HOME": str(base / "home"), "CODEX_HOME": str(base / "codex_home"), "OTHER_API_KEY": "other-secret"}


def test_scrub_removes_the_provider_key(monkeypatch):
    monkeypatch.setenv("RIVER_API_KEY", "river-secret")
    assert hosts.scrub("key=river-secret") == "key=<redacted>"


@pytest.mark.skipif(not shutil.which("sandbox-exec"), reason="macOS only")
@pytest.mark.parametrize("name", [n for n, h in HOSTS.items() if h.sandboxed])
def test_sandbox_hides_the_home_and_blocks_outside_writes(name, tmp_path):
    root = tmp_path.resolve()
    home, session = root / "home", Session(root / "s")
    secret = home / ".ssh" / "id"
    installed = home / ".gemini" / "GEMINI.md"
    for path in (secret, installed):
        path.parent.mkdir(parents=True)
        path.write_text("private", encoding="utf-8")
    session.project.mkdir(parents=True)
    # The profile lets agents write to the system temporary folder, where pytest also works.
    profile = hosts.sandbox_profile(HOSTS[name], session, home).replace(' (subpath "/private/var/folders")', "")

    def allowed(command: str) -> bool:
        return subprocess.run(["sandbox-exec", "-p", profile, "/bin/sh", "-c", command],
                              capture_output=True, timeout=20, check=False).returncode == 0

    assert allowed(f"echo ok > '{session.project}/file'")
    assert not allowed(f"cat '{secret}'")
    assert not allowed(f"cat '{installed}'")
    assert not allowed(f"echo no > '{home}/file'")
    assert not allowed(f"head -c1 '{AGENTS_MD}'")


def test_run_cap_counts_each_host_and_stops_at_the_limit(tmp_path):
    ledger = tmp_path / "runs.jsonl"
    assert [hosts.start_run(ledger, "pi", "x") for _ in range(hosts.RUN_CAP)][-1] == hosts.RUN_CAP
    with pytest.raises(hosts.RunCapReached):
        hosts.start_run(ledger, "pi", "x")
    assert hosts.start_run(ledger, "codex", "x") == 1


TRANSCRIPTS = {
    "opencode": [
        {"type": "tool_use", "part": {"tool": "skill", "state": {"input": {"name": "python-pro"}}}},
        {"type": "tool_use", "part": {"tool": "edit", "state": {"input": {"path": "a.py"}}}},
        {"type": "step_finish", "part": {"tokens": {"input": 10, "output": 2, "reasoning": 1, "cache": {"read": 5}}}},
    ],
    "pi": [
        {"type": "tool_execution_start", "toolName": "read", "args": {"path": ".agents/skills/python-pro/SKILL.md"}},
        {"type": "tool_execution_start", "toolName": "edit", "args": {"path": "a.py"}},
        {"type": "message_end", "message": {"role": "user"}},
        {"type": "message_end", "message": {"role": "assistant", "usage": {"input": 10, "output": 3, "cacheRead": 5}}},
    ],
    "agy": [
        {"event": "step_update", "step_update": {"state": "ACTIVE", "step_type": "tool", "tool_name": "read_file",
         "tool_info": {"parameters": {"Path": "/p/.agents/skills/python-pro/SKILL.md"}}}},
        {"event": "step_update", "step_update": {"state": "ACTIVE", "step_type": "tool", "tool_name": "edit_file"}},
        {"event": "step_update", "step_update": {"state": "DONE", "step_type": "agent_response",
         "usage": {"input_tokens": 10, "output_tokens": 3, "thinking_tokens": 1, "cache_read_tokens": 5}}},
        {"event": "result", "result": {"status": "SUCCESS"}},
    ],
    "claude": [
        {"type": "assistant", "message": {"id": "m", "usage": {"input_tokens": 10, "output_tokens": 1,
         "cache_read_input_tokens": 5}, "content": [
            {"type": "tool_use", "id": "t1", "name": "Skill", "input": {"skill": "python-pro"}},
            {"type": "tool_use", "id": "t2", "name": "Edit", "input": {"file_path": "a.py"}}]}},
        {"type": "result", "usage": {"output_tokens": 3}, "is_error": False},
    ],
}


@pytest.mark.parametrize("name", TRANSCRIPTS)
def test_transcripts_give_the_same_counters(name):
    usage = parse_host_stream(name, ["not json", *map(json.dumps, TRANSCRIPTS[name])])
    assert (usage["calls"], usage["input"], usage["cache_read"], usage["output"]) == (1, 10, 5, 3)
    assert usage["cost"] == pytest.approx(10 + 0.5 + 15)
    assert (usage["tool_calls"], usage["skills_opened"], usage["is_error"]) == (2, ["python-pro"], False)


def test_antigravity_run_ended_by_a_refused_command_is_a_technical_failure():
    result = {"event": "result", "result": {"status": "SUCCESS", "denied_actions": [{"action": "command"}]}}
    assert parse_host_stream("agy", [json.dumps(result)])["is_error"]


def _fake_execute(monkeypatch, results):
    """Replace the agent and the hidden tests; `results` gives the record changes of each call in order."""
    calls = []

    def execute(host_name, session, prompt, model):
        for name in ("out.jsonl", "err.log"):
            (session.root / name).write_text("", encoding="utf-8")
        calls.append(session.root)
        extra = results[len(calls) - 1] if len(calls) <= len(results) else {}
        return {"cost": 100.0, "calls": 1, "duration_s": 1.0, "skills_opened": [], "model": model,
                "infra_error": False, "quota": False, **extra}

    def grade(dest, fixtures):
        (dest / "grade.json").write_text('{"solved": true}', encoding="utf-8")
        return {"solved": True}

    monkeypatch.setattr(hosts, "execute", execute)
    monkeypatch.setattr(hosts, "grade_run", grade)
    monkeypatch.setattr(hosts, "load_tasks", lambda _: [{"id": "t1", "spec": "a"}, {"id": "t2", "spec": "b"}])
    return calls


def test_run_rotates_arms_repeats_one_failure_and_resumes(tmp_path, monkeypatch, app):
    monkeypatch.setattr(hosts, "FIXTURE_DIR", tmp_path / "fixture")
    shutil.copytree(app, tmp_path / "fixture" / "app")
    calls = _fake_execute(monkeypatch, [{"infra_error": True}, {}])
    out, work = tmp_path / "out", tmp_path / "work"
    assert hosts.run_host("pi", ["t1", "t2"], out, work) == "pi: complete"
    order = [f"{path.parent.name}/{path.name}" for path in calls]
    assert order == ["none/t1", "none/t1", "rules/t1", "rules-skills/t1", "rules/t2", "rules-skills/t2", "none/t2"]
    assert hosts.run_host("pi", ["t1", "t2"], out, work) == "pi: complete" and len(calls) == 7
    assert "| pi | none | 2/2 |" in hosts.report(["pi"], out)
    assert hosts.cost_ratio(hosts.load_host("pi", out), "rules", "none")["ratio"] == pytest.approx(1.0)


def test_run_stops_at_a_usage_limit(tmp_path, monkeypatch, app):
    monkeypatch.setattr(hosts, "FIXTURE_DIR", tmp_path / "fixture")
    shutil.copytree(app, tmp_path / "fixture" / "app")
    calls = _fake_execute(monkeypatch, [{"infra_error": True, "quota": True}])
    assert "usage limit" in hosts.run_host("pi", ["t1"], tmp_path / "out", tmp_path / "work")
    assert len(calls) == 1 and not hosts.load_host("pi", tmp_path / "out")


def test_plan_only_without_execute(monkeypatch, capsys):
    monkeypatch.setattr(hosts, "load_tasks", lambda _: [{"id": "t1", "spec": "a"}])
    monkeypatch.setattr(hosts, "run_host", lambda *_: pytest.fail("must not run"))
    hosts.main(["run"])
    assert "5 hosts x 3 runs; cap 30 per host" in capsys.readouterr().out
