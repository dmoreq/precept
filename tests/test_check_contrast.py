"""Tests for the WCAG and APCA contrast checker."""

import json
import subprocess
import sys
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "skills" / "ui-accessibility" / "scripts" / "check_contrast.py"
)


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, check=False, timeout=30,
    )


def test_black_on_white_is_21_to_1():
    result = run("#000", "#ffffff", "--json")
    assert result.returncode == 0, result.stderr
    item = json.loads(result.stdout)[0]
    assert item["ratio"] == 21.0
    assert item["apca_lc"] > 100


def test_dossier_ink_passes_in_both_polarities():
    light = json.loads(run("#22201E", "#F7F4EE", "--json").stdout)[0]
    dark = json.loads(run("#F5EFE6", "#141210", "--json").stdout)[0]
    assert light["ratio"] >= 13 and light["apca_lc"] > 0
    assert dark["ratio"] >= 13 and dark["apca_lc"] < 0


def test_low_contrast_fails_with_exit_1():
    result = run("#999999", "#ffffff")
    assert result.returncode == 1
    assert "FAIL" in result.stdout
    assert run("#999999", "#ffffff", "--min", "2.5").returncode == 0


def test_bad_color_exits_2():
    assert run("zzz", "#fff").returncode == 2
    assert run("#fff").returncode == 2


def test_pairs_file(tmp_path):
    pairs = tmp_path / "pairs.txt"
    pairs.write_text("# comment\n#000 #fff 4.5 body\n#777 #fff 3.0 ui\n", encoding="utf-8")
    result = run("--pairs", str(pairs), "--json")
    assert result.returncode == 0, result.stdout
    assert [item["label"] for item in json.loads(result.stdout)] == ["body", "ui"]


def test_css_semantic_pairs_per_theme(tmp_path):
    css = tmp_path / "tokens.css"
    css.write_text(
        ":root { --text-primary: #22201E; --bg-canvas: #F7F4EE; }\n"
        ':root[data-theme="dark"] { --text-primary: #F5EFE6; --bg-canvas: #141210; }\n',
        encoding="utf-8",
    )
    result = run("--css", str(css), "--json")
    assert result.returncode == 0, result.stdout
    assert len(json.loads(result.stdout)) == 2
    css.write_text(":root { --text-primary: #cccccc; --bg-canvas: #ffffff; }", encoding="utf-8")
    assert run("--css", str(css)).returncode == 1
