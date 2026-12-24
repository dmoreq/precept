"""Offline tests for precept_bench.visualize SVG and HTML Explorer generation."""

from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from precept_bench import probe
from precept_bench.stats import wilson_ci
from precept_bench.visualize import build_skill_forest_svg, build_skill_study_svg, generate_visuals

REPO_ROOT = Path(__file__).resolve().parents[2]
CHECK_HTML_SCRIPT = REPO_ROOT / "skills" / "html-report" / "scripts" / "check_html_report.py"


def _write_sample_jsonl(path: Path, records: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")


def test_visualize_blinding_guard_blocks_test_without_unblind(tmp_path: Path) -> None:
    """Incomplete or un-unblinded split=test must emit only blinded progress."""
    ab_path = tmp_path / "test_ab.jsonl"
    _write_sample_jsonl(
        ab_path,
        [
            {"case_id": "c1", "skill": "code-review", "arm": "bare", "model": "fast", "split": "test", "passed": True, "score": 1.0, "type": "positive"},
            {"case_id": "c1", "skill": "code-review", "arm": "skill", "model": "fast", "split": "test", "passed": True, "score": 1.0, "type": "positive"},
        ],
    )
    svg_dir = tmp_path / "svgs"
    html_out = tmp_path / "report.html"
    written = generate_visuals(ab_path=ab_path, svg_dir=svg_dir, html_path=html_out, unblind=False, expected_total=10)
    names = {p.name for p in written}
    assert "blinded_progress.svg" in names
    assert "ab_arms_trajectory.svg" not in names
    assert "Blinded Benchmark Progress" in html_out.read_text(encoding="utf-8")


def test_visualize_generates_valid_svgs_and_passing_html(tmp_path: Path) -> None:
    """Generated SVGs must be valid XML and HTML must pass check_html_report.py."""
    ab_records = []
    for idx in range(4):
        cid = f"c{idx}"
        sk = "code-review" if idx < 2 else "python-pro"
        for arm, score in (("bare", 0.5), ("agents", 0.75), ("placebo", 0.5), ("skill", 1.0)):
            ab_records.append(
                {
                    "case_id": cid,
                    "skill": sk,
                    "arm": arm,
                    "model": "openai/gpt-5.4-nano",
                    "split": "dev",
                    "type": "healthy_guard" if idx == 3 else "positive",
                    "score": score,
                    "passed": score >= 0.5,
                    "truncated": arm == "bare" and idx == 0,
                    "judge": {"all_pass": score >= 0.5},
                    "judge_criteria": ["Check edge case"],
                }
            )
    ab_path = tmp_path / "dev_ab.jsonl"
    _write_sample_jsonl(ab_path, ab_records)

    routing_path = tmp_path / "dev_routing.jsonl"
    _write_sample_jsonl(
        routing_path,
        [
            {"case_id": "r1", "expected_skill": "code-review", "arm": "routing", "model": "openai/gpt-5.4-nano", "split": "dev", "type": "positive", "all_pass": True, "response": '{"skill": "code-review"}'},
            {"case_id": "r2", "expected_skill": "python-pro", "arm": "routing", "model": "openai/gpt-5.4-nano", "split": "dev", "type": "near_miss", "all_pass": False, "response": '{"skill": "code-minimalism"}'},
        ],
    )

    calib_path = tmp_path / "calib.json"
    calib_path.write_text(
        json.dumps({"n_labeled": 150, "agreement": 0.8867, "cohen_kappa": 0.7711, "tp_both_pass": 74, "tn_both_fail": 59, "fp_judge_only": 10, "fn_human_only": 7}),
        encoding="utf-8",
    )

    svg_dir = tmp_path / "svgs"
    html_out = tmp_path / "report.html"
    generate_visuals(
        ab_path=ab_path,
        svg_dir=svg_dir,
        html_path=html_out,
        routing_path=routing_path,
        calibration_path=calib_path,
    )

    for svg_name in (
        "ab_arms_trajectory.svg",
        "skill_lift_forest.svg",
        "routing_breakdown.svg",
        "calibration_and_safety.svg",
    ):
        svg_text = (svg_dir / svg_name).read_text(encoding="utf-8")
        root = ET.fromstring(svg_text)
        assert root.attrib.get("viewBox"), f"{svg_name} missing viewBox"
        assert "NaN" not in svg_text
        assert "Human" not in svg_text  # the second rater was a model
    arms_text = "".join(ET.parse(svg_dir / "ab_arms_trajectory.svg").getroot().itertext())
    assert "skill - placebo: +50.00 pp (95% CI" in arms_text

    html_text = html_out.read_text(encoding="utf-8")
    assert len(html_text.encode("utf-8")) < 300_000
    assert "chart-tooltip" in html_text
    assert "data-chart-point" in html_text

    proc = subprocess.run(
        [sys.executable, str(CHECK_HTML_SCRIPT), str(html_out)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "PASS" in proc.stdout


def test_skill_study_svg_shows_counts_and_costs() -> None:
    entry = {"k": 3, "n": 187, "rate": 3 / 187, "ci95": list(wilson_ci(3, 187))}
    svg = build_skill_study_svg([("nano & rules", entry, True)], [("Right skill", 0.944, 1.65)], "PILOT")
    root = ET.fromstring(svg)
    text = "".join(root.itertext())
    assert "nano & rules" in text and "3/187" in text and "score 0.94" in text and "1.65x cost" in text
    assert "NaN" not in svg


def test_forest_marks_skills_that_left_the_catalog() -> None:
    row = {"tier": "Non-core", "n": 30, "lift_pp": 4.7, "ci_low_pp": -2.0, "ci_high_pp": 12.7}
    svg = build_skill_forest_svg([{"skill": "verify-and-stop", **row}, {"skill": "polars-duckdb", **row}], "DEV BASELINE")
    texts = [node.text for node in ET.fromstring(svg).iter() if node.text]
    assert texts[texts.index("verify-and-stop") + 1] == "OLD"
    assert texts[texts.index("polars-duckdb") + 1] == "EXP"


def test_probe_sends_nothing_without_execute(monkeypatch, capsys) -> None:
    monkeypatch.setattr(probe, "_list_cli_slugs", lambda: (_ for _ in ()).throw(AssertionError("called")))
    assert probe.main([]) == 0
    assert "Dry run" in capsys.readouterr().out
