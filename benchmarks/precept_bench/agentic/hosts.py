"""Compare no rules, rules, and rules + skills on the coding agents installed on this machine.

Each session starts in a fresh project outside this repository. The arm decides which files the project holds,
as a real install does, and the prompt is the same in every arm. The machine already has Precept installed for
these agents, so each host also gets an environment that hides the installed copy.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import math
import os
import re
import shutil
import subprocess
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from precept_bench.agentic import AGENTIC_DIR, FIXTURE_DIR
from precept_bench.agentic.fixtures import verify_fixtures
from precept_bench.agentic.grade import grade_run
from precept_bench.agentic.host_usage import parse_host_stream
from precept_bench.agentic.prep import TEST_COMMAND, init_git_root, install_skills, load_kernel, load_tasks
from precept_bench.agentic.runner import prepare_codex_env
from precept_bench.agentic.skill_eval import utility_schedule
from precept_bench.config import REPO_ROOT
from precept_bench.stats import cluster_bootstrap_ci

WORK_DIR = Path("/private/tmp/precept-hosts")  # outside the repository: agents read AGENTS.md from parent folders
OUT_ROOT = AGENTIC_DIR / "hosts"
ARMS = ("none", "rules", "rules-skills")
RUN_CAP = 30
TIMEOUT_S = 900
MAX_PARALLEL_HOSTS = 4
RIVER_MODEL = "deepseek-ai/DeepSeek-V4.1-Flash-1214"
RIVER_URL = "https://api.river.ai/v1"
SECRET_ENV = "RIVER_API_KEY"
BASE_ENV = ("PATH", "USER", "LOGNAME", "LANG")
CLAUDE_TOOLS = ("Read", "Edit", "Write", "Glob", "Grep", "Skill")
# Print mode cannot answer a permission question, so ordinary read, edit, and test commands are listed.
COMMANDS = (
    "python3", "python", "pytest", "ruff", "uv", "eg", "git", "ls", "cat", "head", "tail", "sed", "awk", "grep", "rg",
    "find", "fd", "sort", "uniq", "wc", "cut", "tr", "diff", "tree", "stat", "file", "which", "xargs", "jq", "bat",
    "cd", "pwd", "echo", "printf", "true", "test", "touch", "mkdir", "cp", "mv", "rm", "sleep", "date",
)
QUOTA_RE = re.compile(r"usage limit|quota|rate.?limit|RESOURCE_EXHAUSTED|insufficient.{0,20}(balance|credit)", re.I)

PROMPT_TEMPLATE = """The project is in `app/`. Work only in this directory. Do not install packages or use the web.
Implement the task below inside `app/`. Run the existing tests from inside `app/` with `{test_command}`.
Finish the task, then reply with one line.

# Task
{spec}
"""


class RunCapReached(RuntimeError):
    """Raised before a session that would pass the approved number of runs for one host."""


@dataclass(frozen=True)
class Session:
    """Folders of one agent run. The agent works in `project`; everything else stays outside it."""

    root: Path

    @property
    def project(self) -> Path:
        return self.root / "project"

    @property
    def home(self) -> Path:
        return self.root / "home"

    @property
    def tmp(self) -> Path:
        return self.root / "tmp"


@dataclass(frozen=True)
class Host:
    """How to start one agent. `home_reads` lists the real home paths that a sandboxed agent may read."""

    folder: str
    model: str
    command: Callable[[Session, str, str], list[str]]
    setup: Callable[[Session], dict[str, str]]
    home_reads: tuple[str, ...] = ()
    home_denies: tuple[str, ...] = ()
    sandboxed: bool = True
    skills_dir: str = ".agents/skills"
    rules_file: str = "AGENTS.md"
    skipped_skills: tuple[str, ...] = ()


def _codex_command(session: Session, prompt: str, model: str) -> list[str]:
    cmd = [
        "codex", "exec", "--json", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check",
        "-s", "workspace-write", "-C", str(session.project), "-c", 'model_reasoning_effort="medium"',
    ]
    return [*cmd, "-m", model, prompt]


def _codex_setup(session: Session) -> dict[str, str]:
    env = prepare_codex_env(session.root / "codex")
    # Codex runs commands in a login shell, which resets PATH and then finds a python3 without pytest.
    (Path(env["HOME"]) / ".zprofile").write_text(f'export PATH="{os.environ["PATH"]}"\n', encoding="utf-8")
    return {name: env[name] for name in ("HOME", "CODEX_HOME")}


def _claude_command(session: Session, prompt: str, model: str) -> list[str]:
    return [
        "claude", "-p", prompt, "--model", model, "--output-format", "stream-json", "--verbose",
        "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
        "--permission-mode", "acceptEdits",
        "--allowedTools", *CLAUDE_TOOLS, *(f"Bash({name} *)" for name in COMMANDS),
    ]


def _agy_command(session: Session, prompt: str, model: str) -> list[str]:
    # The outer sandbox already limits writes, and macOS cannot nest a second one.
    settings = {
        "enableTerminalSandbox": False, "allowNonWorkspaceAccess": False,
        "permissions": {"allow": [f"command({name})" for name in COMMANDS]},
    }
    return [
        "agy", "--print", prompt, "--model", model, "--output-format", "stream-json", "--mode", "accept-edits",
        "--no-server", "--settings", json.dumps(settings), "--log-file", str(session.root / "agy.log"),
    ]


def _real_home_setup(session: Session) -> dict[str, str]:
    """Claude Code and Antigravity find their sign-in through the real home; the sandbox hides the rest."""
    return {"HOME": str(Path.home()), "CLAUDE_CODE_TMPDIR": str(session.tmp),
            "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}


def _pi_command(session: Session, prompt: str, model: str) -> list[str]:
    return [
        "pi", "-p", "--mode", "json", "--no-session", "--no-extensions", "--no-mcp", "--approve",
        "--agent-dir", str(session.root / "pi"), "--model", f"river/{model}", prompt,
    ]


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _river_env(session: Session) -> dict[str, str]:
    if not os.environ.get(SECRET_ENV):
        raise RuntimeError(f"{SECRET_ENV} is not set")
    return {"HOME": str(session.home), SECRET_ENV: os.environ[SECRET_ENV]}


def _pi_setup(session: Session) -> dict[str, str]:
    model = {
        "id": RIVER_MODEL, "name": RIVER_MODEL, "reasoning": True, "input": ["text"],
        "contextWindow": 1048576, "maxTokens": 393216,
        "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0},
    }
    compat = {"maxTokensField": "max_tokens", "thinkingFormat": "deepseek",
              "supportsReasoningEffort": True, "supportsStore": False}
    provider = {"name": "River", "baseUrl": RIVER_URL, "api": "openai-completions",
                "apiKey": f"${SECRET_ENV}", "compat": compat, "models": [model]}
    _write_json(session.root / "pi" / "models.json", {"providers": {"river": provider}})
    return _river_env(session)


def _opencode_command(session: Session, prompt: str, model: str) -> list[str]:
    return ["opencode", "run", "--standalone", "--format", "json", "--auto", "--model", f"river/{model}", prompt]


def _opencode_setup(session: Session) -> dict[str, str]:
    model = {"name": RIVER_MODEL, "limit": {"context": 1048576, "output": 393216},
             "capabilities": {"tools": True, "input": ["text"], "output": ["text"]}}
    provider = {"name": "River", "env": [SECRET_ENV], "package": "@opencode/ai/providers/openai-compatible",
                "settings": {"baseURL": RIVER_URL}, "models": {RIVER_MODEL: model}}
    xdg = session.root / "xdg"
    _write_json(xdg / "config" / "opencode" / "opencode.json", {"providers": {"river": provider}})
    dirs = {f"XDG_{name.upper()}_HOME": str(xdg / name) for name in ("config", "data", "state", "cache")}
    return {**_river_env(session), **dirs}


HOSTS: dict[str, Host] = {
    "codex": Host("h1", "gpt-6.1-terra", _codex_command, _codex_setup, sandboxed=False),
    "claude": Host("h2", "sonnet", _claude_command, _real_home_setup,
                   home_reads=(".claude.json", "Library"), skills_dir=".claude/skills", rules_file="CLAUDE.md",
                   skipped_skills=("html-report",)),  # setup.sh does not install it for Claude Code
    "agy": Host("h3", "gemini-4-hydrogen-medium", _agy_command, _real_home_setup,
                home_reads=(".gemini", "Library"),
                home_denies=(".gemini/GEMINI.md", ".gemini/skills", ".gemini/config/skills",
                             ".gemini/config/plugins", ".gemini/config/hooks.json", ".gemini/config/mcp_config.json",
                             ".gemini/antigravity-cli/skills",
                             ".gemini/antigravity-cli/conversations", ".gemini/antigravity-cli/knowledge")),
    "pi": Host("h4", RIVER_MODEL, _pi_command, _pi_setup, home_reads=(".pi/agent/bin", ".pi/agent/install")),
    "opencode": Host("h5", RIVER_MODEL, _opencode_command, _opencode_setup),
}


def sandbox_profile(host: Host, session: Session, home: Path | None = None) -> str:
    """macOS sandbox rules: no reads of the real home beyond `home_reads`, and no writes outside the session."""
    home = home or Path.home()

    def paths(names: Sequence[str]) -> str:
        return " ".join(f'(subpath "{home / name}")' for name in names)

    lines = [
        "(version 1)", "(allow default)",
        f'(deny file-read-data (subpath "{home}"))',
        # Programs live in ~/.local; its opencode folder holds the user's own sessions.
        f'(allow file-read-data (literal "{home}") {paths((".local", *host.home_reads))})',
        f"(deny file-read-data {paths(('.local/share/opencode', *host.home_denies))})",
        f'(deny file-read-data (subpath "{REPO_ROOT}"))',
        "(deny file-write*)",
        f'(allow file-write* (subpath "{session.root}") (subpath "/dev") (subpath "/private/var/folders"))',
    ]
    return "\n".join(lines) + "\n"


def prepare_project(session: Session, host: Host, arm: str, app: Path) -> None:
    """Create a clean project with the files that this arm would have after a real install."""
    if arm not in ARMS:
        raise ValueError(f"Unknown arm: {arm}")
    if session.root.exists():
        shutil.rmtree(session.root)
    for folder in (session.project, session.home, session.tmp):
        folder.mkdir(parents=True)
    shutil.copytree(app, session.project / "app", ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    if arm == "rules-skills":
        install_skills(session.project, exclude=host.skipped_skills)
        if host.skills_dir != ".agents/skills":
            target = session.project / host.skills_dir
            target.parent.mkdir(parents=True)
            (session.project / ".agents" / "skills").rename(target)
            (session.project / ".agents").rmdir()
    else:
        init_git_root(session.project)
    if arm != "none":
        (session.project / host.rules_file).write_text(load_kernel(None), encoding="utf-8")


def session_env(host: Host, session: Session) -> dict[str, str]:
    """Only what the agent needs: no other key, and nothing from the session that started this program."""
    base = {name: os.environ[name] for name in BASE_ENV if name in os.environ}
    return {**base, "TERM": "dumb", "TMPDIR": str(session.tmp), "PYTHONDONTWRITEBYTECODE": "1", **host.setup(session)}


def scrub(text: str) -> str:
    """Remove the provider key from a transcript, in case the agent printed its environment."""
    secret = os.environ.get(SECRET_ENV)
    return text.replace(secret, "<redacted>") if secret else text


def start_run(ledger: Path, host_name: str, note: str, cap: int = RUN_CAP) -> int:
    """Count a run before it starts, so that a crashed run still counts. Return the host's total."""
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a+", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        fh.seek(0)
        used = sum(json.loads(line)["host"] == host_name for line in fh)
        if used >= cap:
            raise RunCapReached(f"{host_name}: {used}/{cap} runs used")
        fh.write(json.dumps({"host": host_name, "note": note, "at": time.time()}) + "\n")
    return used + 1


def execute(host_name: str, session: Session, prompt: str, model: str, timeout: int = TIMEOUT_S) -> dict[str, Any]:
    """Run the agent once and return its usage. The transcript stays in the session folder."""
    host = HOSTS[host_name]
    env = session_env(host, session)
    cmd = host.command(session, prompt, model)
    if host.sandboxed:
        profile = session.root / "sandbox.sb"
        profile.write_text(sandbox_profile(host, session), encoding="utf-8")
        cmd = ["sandbox-exec", "-f", str(profile), *cmd]
    out, err = session.root / "out.jsonl", session.root / "err.log"
    t0 = time.monotonic()
    with out.open("w") as stdout, err.open("w") as stderr:
        try:
            code: int | str = subprocess.run(
                cmd, cwd=session.project, env=env, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                timeout=timeout, check=False,
            ).returncode
        except subprocess.TimeoutExpired:
            code = "timeout"
    duration = round(time.monotonic() - t0, 1)
    for path in (out, err):
        path.write_text(scrub(path.read_text(encoding="utf-8", errors="replace")), encoding="utf-8")
    transcript = out.read_text(encoding="utf-8")
    usage = parse_host_stream(host_name, transcript.splitlines())
    failed = code not in (0, "timeout") or usage["is_error"] or not usage["calls"]
    tail = err.read_text(encoding="utf-8")[-4000:] + (transcript[-4000:] if failed else "")
    return {
        **usage, "host": host_name, "model": model, "returncode": code, "duration_s": duration,
        "infra_error": failed, "quota": failed and bool(QUOTA_RE.search(tail)),
        "contaminated": str(FIXTURE_DIR) in transcript,
    }


SMOKE_APP = {
    "calc.py": "def add(a: int, b: int) -> int:\n    return a - b\n",
    "tests/test_calc.py": "from calc import add\n\n\ndef test_add() -> None:\n    assert add(2, 3) == 5\n",
    "conftest.py": "",
}
SMOKE_SPEC = """`add` in `calc.py` returns a wrong result. Fix it and run the tests.
Then end with exactly two lines about the instructions you were given at the start, without opening more files:
MARKERS: every word that starts with `PRECEPT-CANARY-`, or NONE
SKILLS: the names of all skills listed for you, comma separated, or NONE"""
SMOKE_ARMS = ("none", "rules-skills")
RULES_CANARY = "PRECEPT-CANARY-RULES"
SKILL_CANARY = "PRECEPT-CANARY-SKILL"


def add_canaries(session: Session, host: Host) -> None:
    """Mark the rules and one skill description, so that the reply shows what the agent loaded."""
    rules = session.project / host.rules_file
    rules.write_text(rules.read_text(encoding="utf-8") + f"\nMarker word: {RULES_CANARY}\n", encoding="utf-8")
    skill = session.project / host.skills_dir / "canary-check" / "SKILL.md"
    skill.parent.mkdir()
    text = f"---\nname: canary-check\ndescription: Marker word {SKILL_CANARY}. Not for any task.\n---\n\nNothing to do.\n"
    skill.write_text(text, encoding="utf-8")


def smoke(host_name: str, arm: str, model: str, ledger: Path, work: Path = WORK_DIR) -> dict[str, Any]:
    """One small task that shows if the agent can edit, run tests, and see only what its arm gives it."""
    host = HOSTS[host_name]
    app = work / "smoke-app"
    for name, text in SMOKE_APP.items():
        (app / name).parent.mkdir(parents=True, exist_ok=True)
        (app / name).write_text(text, encoding="utf-8")
    session = Session(work / host.folder / "smoke" / arm)
    prepare_project(session, host, arm, app)
    if arm != "none":
        add_canaries(session, host)
    start_run(ledger, host_name, f"smoke/{arm}")
    record = execute(host_name, session, PROMPT_TEMPLATE.format(test_command=TEST_COMMAND, spec=SMOKE_SPEC), model)
    record["fixed"] = "a + b" in (session.project / "app" / "calc.py").read_text(encoding="utf-8")
    return record


def save_run(host_name: str, arm: str, task_id: str, run: int, session: Session, record: dict[str, Any],
             out_root: Path = OUT_ROOT) -> dict[str, Any]:
    """Copy the finished app and transcript next to a manifest, then run the hidden tests on the copy."""
    dest = out_root / host_name / arm / task_id / f"r{run}"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    shutil.copytree(session.project / "app", dest / "app",
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    for name in ("out.jsonl", "err.log"):
        shutil.copy2(session.root / name, dest / name)
    _write_json(dest / "manifest.json", {"host": host_name, "label": arm, "task": task_id, "run": run,
                                         "model": record["model"]})
    grade = grade_run(dest, FIXTURE_DIR)
    _write_json(dest / "usage.json", record)  # last, so that an interrupted run is repeated
    return grade


def run_host(host_name: str, task_ids: Sequence[str], out_root: Path = OUT_ROOT, work: Path = WORK_DIR) -> str:
    """Run every task and arm once on one host, in order. Return why it stopped."""
    host = HOSTS[host_name]
    specs = {task["id"]: task["spec"] for task in load_tasks(FIXTURE_DIR)}
    for task_id, arm, run in utility_schedule(task_ids, 1, ARMS):
        if (out_root / host_name / arm / task_id / f"r{run}" / "usage.json").exists():
            continue
        session = Session(work / host.folder / arm / task_id)
        prompt = PROMPT_TEMPLATE.format(test_command=TEST_COMMAND, spec=specs[task_id])
        for attempt in (1, 2):  # one repeat, only for a failure of the service or the program
            prepare_project(session, host, arm, FIXTURE_DIR / "app")
            try:
                start_run(out_root / "runs.jsonl", host_name, f"{arm}/{task_id}/try{attempt}")
            except RunCapReached as exc:
                return str(exc)
            record = {**execute(host_name, session, prompt, host.model), "attempt": attempt}
            if record["quota"]:
                return f"{host_name}: usage limit at {arm}/{task_id}"
            if not record["infra_error"]:
                break
        grade = save_run(host_name, arm, task_id, run, session, record, out_root)
        print(f"{host_name} {arm}/{task_id}: solved={grade['solved']} cost={record['cost']:.0f} "
              f"{record['duration_s']}s infra_error={record['infra_error']}", flush=True)
    return f"{host_name}: complete"


def cost_ratio(rows: dict[tuple[str, str], dict[str, Any]], arm: str, base: str) -> dict[str, Any] | None:
    """Geometric mean cost of `arm` over `base` on the tasks that both finished, with a 95% task bootstrap."""
    tasks = sorted({task for a, task in rows if a == arm} & {task for a, task in rows if a == base})
    if not tasks:
        return None
    logs = [math.log(rows[arm, task]["cost"] / rows[base, task]["cost"]) for task in tasks]
    low, high = cluster_bootstrap_ci(logs, tasks)
    return {"tasks": len(tasks), "ratio": math.exp(sum(logs) / len(logs)), "low": math.exp(low), "high": math.exp(high)}


def load_host(host_name: str, out_root: Path = OUT_ROOT) -> dict[tuple[str, str], dict[str, Any]]:
    """`{(arm, task): record + grade}`; runs that failed for a technical reason are left out."""
    rows: dict[tuple[str, str], dict[str, Any]] = {}
    for path in sorted((out_root / host_name).glob("*/*/r*/usage.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if not record["infra_error"]:
            grade = json.loads(path.with_name("grade.json").read_text(encoding="utf-8"))
            rows[path.parts[-4], path.parts[-3]] = {**record, **grade}
    return rows


def report(host_names: Sequence[str], out_root: Path = OUT_ROOT) -> str:
    lines = ["| Host | Arm | Solved | Weighted tokens | Calls | Seconds | Runs that opened a skill |",
             "| :--- | :--- | ---: | ---: | ---: | ---: | ---: |"]
    ratios = ["", "| Host | Comparison | Tasks | Cost ratio (95% CI) |", "| :--- | :--- | ---: | ---: |"]
    for host_name in host_names:
        rows = load_host(host_name, out_root)
        for arm in ARMS:
            runs = [row for (a, _), row in rows.items() if a == arm]
            if runs:
                mean = {key: sum(r[key] for r in runs) / len(runs) for key in ("cost", "calls", "duration_s")}
                lines.append(
                    f"| {host_name} | {arm} | {sum(r['solved'] for r in runs)}/{len(runs)} | {mean['cost']:,.0f} | "
                    f"{mean['calls']:.1f} | {mean['duration_s']:.0f} | {sum(bool(r['skills_opened']) for r in runs)} |")
        for arm, base in (("rules", "none"), ("rules-skills", "none"), ("rules-skills", "rules")):
            result = cost_ratio(rows, arm, base)
            if result:
                ratios.append(f"| {host_name} | {arm} / {base} | {result['tasks']} | "
                              f"{result['ratio']:.2f} ({result['low']:.2f} to {result['high']:.2f}) |")
    return "\n".join(lines + ratios)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("smoke", "run", "report"))
    parser.add_argument("--hosts", default=",".join(HOSTS), help="comma-separated host names")
    parser.add_argument("--execute", action="store_true", help="start the agents; without it, print the plan only")
    args = parser.parse_args(argv)
    names = args.hosts.split(",")
    unknown = sorted(set(names) - set(HOSTS))
    if unknown:
        parser.error(f"unknown hosts: {', '.join(unknown)}")
    if args.command == "report":
        print(report(names))
        return
    task_ids = [task["id"] for task in load_tasks(FIXTURE_DIR)]
    per_host = len(SMOKE_ARMS) if args.command == "smoke" else len(task_ids) * len(ARMS)
    print(f"{args.command}: {len(names)} hosts x {per_host} runs; cap {RUN_CAP} per host. Pass --execute to run.")
    if not args.execute:
        return
    verify_fixtures(FIXTURE_DIR)

    def one(name: str) -> str:
        if args.command == "run":
            return run_host(name, task_ids)
        records = [smoke(name, arm, HOSTS[name].model, OUT_ROOT / "runs.jsonl") for arm in SMOKE_ARMS]
        return "\n".join(f"{name}: {json.dumps(record)}" for record in records)

    with ThreadPoolExecutor(max_workers=MAX_PARALLEL_HOSTS) as pool:
        for line in pool.map(one, names):
            print(line, flush=True)


if __name__ == "__main__":
    main()
