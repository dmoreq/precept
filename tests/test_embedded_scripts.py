"""Tests that parse and run the shell scripts embedded in skill references."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_DIR = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_DIR / "skills"
GATES = SKILLS_DIR / "precommit-initialization" / "references" / "hygiene-gate-scripts.md"
FENCE = re.compile(r"^```(?:bash|sh)\n(.*?)^```", re.DOTALL | re.MULTILINE)


def shell_scripts(path: Path) -> list[str]:
    """Return fenced shell blocks that are whole scripts: they start with a shebang."""
    blocks = FENCE.findall(path.read_text(encoding="utf-8"))
    return [block for block in blocks if block.startswith("#!")]


def install_gate(repo: Path, marker: str, name: str) -> Path:
    """Write the gate script that contains `marker` to tests/scripts/, where it expects to live."""
    matches = [script for script in shell_scripts(GATES) if marker in script]
    assert len(matches) == 1, f"expected one gate script with '{marker}', found {len(matches)}"
    target = repo / "tests" / "scripts" / name
    target.parent.mkdir(parents=True)
    target.write_text(matches[0], encoding="utf-8")
    return target


def run_script(script: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(script)], capture_output=True, text=True, check=False, timeout=30
    )


def test_embedded_shell_scripts_parse(tmp_path):
    """Every embedded script parses; Makefile-style `$$` once broke all three gates."""
    found = 0
    for markdown in sorted(SKILLS_DIR.rglob("*.md")):
        for index, script in enumerate(shell_scripts(markdown)):
            found += 1
            # `$$` is the shell PID. It is only correct inside a Makefile recipe, never in a script file.
            assert "$$" not in script, f"{markdown} script {index} uses '$$'"
            target = tmp_path / f"{markdown.parent.parent.name}_{markdown.stem}_{index}.sh"
            target.write_text(script, encoding="utf-8")
            result = subprocess.run(
                ["bash", "-n", str(target)],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            assert result.returncode == 0, f"{markdown} script {index}: {result.stderr}"
    assert found >= 3, "expected the three precommit gate scripts"


@pytest.mark.skipif(shutil.which("git") is None, reason="the hygiene gate lists files with git")
def test_hygiene_gate_blocks_private_paths(tmp_path):
    """The hygiene gate passes a clean repository and blocks a private home path."""
    repo = tmp_path / "repo"
    script = install_gate(repo, "LEAK_PATTERNS", "hygiene_check.sh")
    source = repo / "app.py"
    source.write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, timeout=30)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, timeout=30)

    clean = run_script(script)
    assert clean.returncode == 0, clean.stderr

    # Built from parts so that this file does not hold a private-path literal itself.
    leak = "/".join(("", "Users", "someone", "project"))
    source.write_text(f'HOME = "{leak}"\n', encoding="utf-8")
    blocked = run_script(script)
    assert blocked.returncode == 1, blocked.stdout + blocked.stderr
    assert "private-leakage" in blocked.stderr


def test_write_path_gate_detects_writes_and_grep_errors(tmp_path):
    """The write-path gate blocks a write call and never passes when grep itself fails."""
    repo = tmp_path / "repo"
    script = install_gate(repo, "WRITE_PATTERN", "write_path_check.sh")
    src = repo / "src"
    src.mkdir()
    (src / "reader.py").write_text("text = open(path).read()\n", encoding="utf-8")

    clean = run_script(script)
    assert clean.returncode == 0, clean.stderr

    (src / "writer.py").write_text('open(path, "w").write(data)\n', encoding="utf-8")
    blocked = run_script(script)
    assert blocked.returncode == 1, blocked.stdout + blocked.stderr
    assert "unconfined-write" in blocked.stderr

    # An unbalanced pattern once made grep exit 2 while `|| true` reported a pass.
    shutil.rmtree(src)
    errored = run_script(script)
    assert errored.returncode == 2, errored.stdout + errored.stderr
    assert "grep failed" in errored.stderr
