"""Offline unit tests for precept-bench v2 harness using fake LLMs and known-value fixtures."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from precept_bench.budget import (
    PlannedCall,
    evaluate_budget,
    parse_quota_json,
)
from precept_bench.cases import load_cases, write_lock
from precept_bench.catalog import generate_placebo_map, load_catalog, load_skill_body, skill_to_cluster_map
from precept_bench.config import CORE_SKILLS, ModelSpec
from precept_bench.graders import compute_case_score, grade_check
from precept_bench.leakage import check_case_leakage
from precept_bench.ledger import Ledger, make_cache_key
from precept_bench.prompts import (
    BARE_SYSTEM_PROMPT,
    build_system_prompt,
    build_user_prompt,
    shuffle_catalog_for_case,
)
from precept_bench.report import render_markdown_report
from precept_bench.stats import (
    bh,
    cluster_bootstrap_ci,
    cohen_kappa,
    holm,
    noninferiority,
    paired_signflip_pvalue,
    required_n_paired,
    skill_balanced_mean,
    wilson_ci,
)
from precept_bench.tasks import invoke_cached_prompt


class FakeLLM:
    """Minimal fake LLM matching llm.prompt() interface."""

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls: list[dict[str, Any]] = []

    def prompt(self, message: str, **kwargs: Any) -> str:
        self.calls.append({"message": message, **kwargs})
        return self.reply


def test_catalog_and_placebo_map() -> None:
    import re

    catalog = load_catalog()
    assert len(catalog) == 27
    pmap = generate_placebo_map(out_path=None)
    assert len(pmap) == 27
    clusters = skill_to_cluster_map()
    for skill, entry in pmap.items():
        placebo = entry["placebo"]
        assert clusters[skill] != clusters[placebo]
        assert not re.search(rf"(?<![A-Za-z0-9_-]){re.escape(skill)}(?![A-Za-z0-9_-])", load_skill_body(placebo))
        assert not re.search(rf"(?<![A-Za-z0-9_-]){re.escape(placebo)}(?![A-Za-z0-9_-])", load_skill_body(skill))
        if skill in CORE_SKILLS:
            assert entry["rel_len_diff"] <= 0.25
            assert "warning" not in entry


def test_build_system_prompts_and_shuffle() -> None:
    assert build_system_prompt("bare") == BARE_SYSTEM_PROMPT
    assert "Global Agent Rules" in build_system_prompt("agents")
    assert "# Active skill" in build_system_prompt("skill", skill_name="code-minimalism")
    placebo_sys = build_system_prompt("placebo", skill_name="code-minimalism")
    assert "# Active skill" in placebo_sys
    assert "Code Minimalism Skill" not in placebo_sys

    cat = load_catalog()
    s1 = shuffle_catalog_for_case(cat, "case-a")
    s2 = shuffle_catalog_for_case(cat, "case-b")
    assert [x["name"] for x in s1] != [x["name"] for x in s2]
    assert s1 == shuffle_catalog_for_case(cat, "case-a")


def test_case_lock_rejects_missing_or_modified(tmp_path: Path) -> None:
    case_file = tmp_path / "sample.yaml"
    case_file.write_text(
        "cases:\n"
        "  - case_id: c1\n"
        "    skill: code-minimalism\n"
        "    kind: ab\n"
        "    type: positive\n"
        "    prompt: Simplify this\n",
        encoding="utf-8",
    )
    lock_file = tmp_path / "LOCK.json"

    with pytest.raises(ValueError, match="Lock file missing"):
        load_cases([case_file], verify=True, lock_file=lock_file, base_dir=tmp_path)

    write_lock([case_file], lock_file=lock_file, base_dir=tmp_path)
    assert len(load_cases([case_file], verify=True, lock_file=lock_file, base_dir=tmp_path)) == 1

    gone = tmp_path / "gone.yaml"
    gone.write_text("cases: []\n", encoding="utf-8")
    write_lock([gone], lock_file=lock_file, base_dir=tmp_path)
    gone.unlink()
    assert set(write_lock([case_file], lock_file=lock_file, base_dir=tmp_path)) == {"sample.yaml"}

    case_file.write_text(case_file.read_text(encoding="utf-8") + "    max_output_tokens: 500\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Hash mismatch"):
        load_cases([case_file], verify=True, lock_file=lock_file, base_dir=tmp_path)


def test_ledger_hit_and_seed_key(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "ledger.sqlite")
    llm = FakeLLM("minimal result")
    try:
        r0, hit0, _, _ = invoke_cached_prompt(llm, "fast-slug", "sys", "usr", 200, ledger, seed=0)
        r0b, hit0b, _, _ = invoke_cached_prompt(llm, "fast-slug", "sys", "usr", 200, ledger, seed=0)
        r1, hit1, _, _ = invoke_cached_prompt(llm, "fast-slug", "sys", "usr", 200, ledger, seed=1)
        assert r0 == r0b == r1 == "minimal result"
        assert hit0 is False and hit0b is True and hit1 is False
        assert len(llm.calls) == 2
        assert llm.calls[0]["seed"] == 0
        assert llm.calls[1]["seed"] == 1
    finally:
        ledger.close()


def test_monthly_and_daily_budget_guard(tmp_path: Path) -> None:
    raw = '[{"period": "Daily", "remaining": "$10.00"}, {"period": "Monthly", "remaining": "$8.00"}]'
    q = parse_quota_json(raw)
    assert q.daily_remaining_usd == 10.0
    assert q.monthly_remaining_usd == 8.0

    ledger = Ledger(tmp_path / "ledger.sqlite")
    models = {"frontier": ModelSpec("frontier", "claude", input_per_1m=100.0, output_per_1m=500.0)}
    calls = [PlannedCall("c1", "agents", "frontier", "sys", "usr", 8000, {"max_tokens": 8000, "seed": 0})]
    try:
        # Monthly cap = 8 - 5 = $3.00 < 0.7 * 10 = $7.00; est cost ~$4.00 > $3.00
        summary = evaluate_budget(calls, ledger, models, q)
        assert summary.max_allowed_usd == pytest.approx(3.0)
        assert summary.exceeded is True

        key = make_cache_key("sys", "usr", "claude", {"max_tokens": 8000, "seed": 0})
        ledger.put(key, "claude", "cached")
        summary2 = evaluate_budget(calls, ledger, models, q)
        assert summary2.exceeded is False
    finally:
        ledger.close()


def test_graders_construct_separation(tmp_path: Path) -> None:
    det = [
        grade_check("def ok():\n    return 1\n", {"type": "python_parses", "construct": "quality"}),
        grade_check("no keyword", {"type": "regex_present", "pattern": "Critical", "construct": "format"}),
    ]
    score, all_pass = compute_case_score(det, [{"criterion": "good", "passed": True}])
    assert score == 1.0
    assert all_pass is True

    assert grade_check("clean", "no_emoji", work_dir=tmp_path)["passed"]
    assert "Fixture" in build_user_prompt({"prompt": "hi", "kind": "ab", "fixtures": {"a.py": "x=1"}})


def test_stats_known_values() -> None:
    assert skill_balanced_mean([1.0, 1.0, 0.0], ["a", "a", "b"]) == pytest.approx(0.5)
    assert paired_signflip_pvalue([1.0] * 12, n_perm=500, seed=1) < 0.01
    lo, hi = cluster_bootstrap_ci([0.5, 0.6, 0.4, 0.5], ["a", "a", "b", "b"], n_boot=200, seed=1)
    assert 0.4 <= lo <= hi <= 0.6
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    qvals, rej = bh([0.01, 0.04, 0.20], q=0.10)
    assert rej == [True, True, False]
    wlo, whi = wilson_ci(90, 100)
    assert 0.82 < wlo < 0.90 < whi < 0.96
    ni = noninferiority([0.0, 0.0, 0.0, 0.0], margin=-0.05, n_boot=200, seed=1)
    assert ni["passed"] is True
    assert cohen_kappa([1, 1, 0, 0], [1, 1, 0, 0]) == pytest.approx(1.0)
    assert required_n_paired(0.30, delta=0.10, alpha=0.05, power=0.80) == 56


def test_leakage_detector() -> None:
    skill_text = "Use `# ponytail:` ceiling markers and `Zero-Decision` specs. Never build single-implementation interfaces for trivial scripts."
    agents_text = "Keep code clean."
    leaky = {"case_id": "x1", "skill": "code-minimalism", "prompt": "Add a ponytail marker", "judge_criteria": []}
    res_leaky = check_case_leakage(leaky, skill_text, agents_text)
    assert res_leaky["flagged"] is True
    assert "ponytail" in res_leaky["jargon_matches"]

    clean = {"case_id": "x2", "skill": "code-minimalism", "prompt": "Write a tiny CSV reader", "judge_criteria": ["Uses stdlib csv"]}
    assert check_case_leakage(clean, skill_text, agents_text)["flagged"] is False


def test_blind_report_guard() -> None:
    records = [
        {"case_id": "c1", "skill": "code-minimalism", "expected_skill": "code-minimalism", "split": "test", "type": "positive", "arm": "skill", "model": "m1", "score": 1.0, "passed": True},
        {"case_id": "c1", "skill": "code-minimalism", "expected_skill": "code-minimalism", "split": "test", "type": "positive", "arm": "placebo", "model": "m1", "score": 0.0, "passed": False},
    ]
    blind_md = render_markdown_report(records, unblind=False, expected_total=10)
    assert "Unblinding Blocked" in blind_md
    assert "Lift vs Placebo" not in blind_md

    unblind_md = render_markdown_report(records, unblind=True)
    assert "H1 — Package-Wide Skill vs Placebo" in unblind_md

    unjudged = [
        {"case_id": "c1", "skill": "code-minimalism", "split": "dev", "type": "positive", "arm": "skill", "model": "m1", "judge_criteria": ["ok"], "judge": None, "score": None, "passed": None}
    ]
    req_md = render_markdown_report(unjudged, unblind=True, require_judged=True)
    assert "Judging Incomplete" in req_md

    from precept_bench.report import _paired_diffs

    mixed = [
        {"case_id": "ok1", "skill": "code-minimalism", "type": "positive", "arm": "skill", "model": "m1", "judge_criteria": ["ok"], "judge": [{"passed": True}], "score": 1.0},
        {"case_id": "ok1", "skill": "code-minimalism", "type": "positive", "arm": "placebo", "model": "m1", "judge_criteria": ["ok"], "judge": [{"passed": False}], "score": 0.0},
        {"case_id": "err1", "skill": "code-minimalism", "type": "positive", "arm": "skill", "model": "m1", "judge_criteria": ["ok"], "judge": None, "judge_error": "TimeoutError", "score": 1.0},
        {"case_id": "err1", "skill": "code-minimalism", "type": "positive", "arm": "placebo", "model": "m1", "judge_criteria": ["ok"], "judge": [{"passed": True}], "score": 1.0},
    ]
    pairs, excluded = _paired_diffs(mixed, "skill", "placebo")
    assert excluded == 1
    assert len(pairs["m1"]) == 1
    assert pairs["m1"][0]["case_id"] == "ok1"


def test_judge_cache_skips_llm(tmp_path: Path, monkeypatch: Any) -> None:
    from precept_bench.budget import QuotaInfo
    from precept_bench.judge import judge_records

    calls = 0

    def fake_run_judge(response_text: str, criteria: list[str], judge_llm: Any, user_prompt: str = "") -> list[dict[str, Any]]:
        nonlocal calls
        calls += 1
        return [{"criterion": c, "passed": True, "detail": "ok"} for c in criteria]

    monkeypatch.setattr("precept_bench.judge.run_judge_checks", fake_run_judge)
    ledger = Ledger(tmp_path / "ledger.sqlite")
    records = [
        {
            "case_id": "c1",
            "skill": "code-minimalism",
            "arm": "skill",
            "user_prompt": "Write CSV reader",
            "response": "import csv",
            "deterministic": [],
            "judge_criteria": ["Uses stdlib csv"],
            "judge": None,
        }
    ]
    q = QuotaInfo(10.0, 50.0)
    try:
        out1 = judge_records(records, judge_llm=object(), judge_slug="google/gemini-3-flash-preview", ledger=ledger, quota_override=q, refresh_auth=False)
        out2 = judge_records(records, judge_llm=object(), judge_slug="google/gemini-3-flash-preview", ledger=ledger, quota_override=q, refresh_auth=False)
        assert calls == 1
        assert out1[0]["score"] == 1.0
        assert out2[0]["score"] == 1.0
    finally:
        ledger.close()


def test_deferred_judge_sets_score_none(tmp_path: Path) -> None:
    from precept_bench.tasks import run_skill_arm_case

    ledger = Ledger(tmp_path / "ledger.sqlite")
    llm = FakeLLM("def f(): pass")
    case = {
        "case_id": "c-defer",
        "skill": "code-minimalism",
        "kind": "ab",
        "type": "positive",
        "prompt": "Write minimal helper",
        "judge_criteria": ["Uses stdlib"],
    }
    try:
        rec = run_skill_arm_case.run(
            llm=llm,
            judge_llm=None,
            case=case,
            arm="skill",
            model_slug="fast-slug",
            ledger=ledger,
            split="dev",
        ).result
        assert rec["score"] is None
        assert rec["all_pass"] is None
        assert rec["passed"] is None
    finally:
        ledger.close()


def test_labeling_isolates_judge_verdict_from_det_checks(tmp_path: Path) -> None:
    import csv
    import json
    from precept_bench.labeling import export_labeling_sheet, score_labeling_sheet

    judged_path = tmp_path / "results.judged.jsonl"
    rec = {
        "case_id": "c-lbl",
        "skill": "code-minimalism",
        "arm": "skill",
        "user_prompt": "Keep it short",
        "response": "ok",
        "judge_criteria": ["Clear"],
        "judge": [{"criterion": "Clear", "passed": True, "detail": "ok"}],
        "deterministic": [{"name": "max_lines:1", "passed": False, "construct": "quality"}],
        "score": 0.5,
        "all_pass": False,
    }
    judged_path.write_text(json.dumps(rec) + "\n", encoding="utf-8")
    out_csv = tmp_path / "sheet.csv"
    out_key = tmp_path / "key.json"
    assert export_labeling_sheet(judged_path, out_csv, out_key, n_total=1) == 1
    key = json.loads(out_key.read_text(encoding="utf-8"))
    assert key["S001"]["judge_all_pass"] is True
    assert key["S001"]["combined_all_pass"] is False

    rows = list(csv.DictReader(out_csv.open(encoding="utf-8")))
    rows[0]["human_all_pass"] = "1"
    with out_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    res = score_labeling_sheet(out_csv, out_key)
    assert res["agreement"] == 1.0
    assert res["cohen_kappa"] == 1.0


def test_materialize_ablation_kernel_and_arm_subset(tmp_path):
    from precept_bench.config import AGENTS_MD
    from precept_bench.run import build_planned_calls, materialize_ablation_kernel

    original = AGENTS_MD.read_text(encoding="utf-8")
    out_path = materialize_ablation_kernel(["term-lag"], base_path=AGENTS_MD, work_dir=tmp_path)
    assert out_path == tmp_path / "agents_term-lag.md"
    assert out_path.read_text(encoding="utf-8") != original
    assert AGENTS_MD.read_text(encoding="utf-8") == original

    cases = [{"case_id": "c1", "skill": "code-review", "kind": "ab", "prompt": "Review this."}]
    planned = build_planned_calls(
        "ab", cases, ["fast"], catalog=[], agents_md_path=out_path, arms=("bare", "agents")
    )
    assert [p.arm for p in planned] == ["bare", "agents"]
    assert "After targeted tests pass" in planned[1].system_prompt


@pytest.mark.parametrize("split", ["dev", "test"])
@pytest.mark.parametrize("suite", ["routing", "ab"])
def test_locked_suites_plan_against_current_catalog(suite: str, split: str) -> None:
    from precept_bench.cases import discover_suite_files, validate_case_skills
    from precept_bench.run import ARMS, build_planned_calls

    catalog = load_catalog()
    cases = load_cases(discover_suite_files(suite, split=split))
    validate_case_skills(cases, catalog)
    assert {c["skill"] for c in cases} == {item["name"] for item in catalog}
    planned = build_planned_calls(suite, cases, ["fast"], catalog)
    assert len(planned) == len(cases) * (len(ARMS) if suite == "ab" else 1)


def test_catalog_config_and_placebo_map_stay_in_sync() -> None:
    from precept_bench.catalog import load_placebo_map

    names = {item["name"] for item in load_catalog()}
    assert set(skill_to_cluster_map()) == names
    assert set(CORE_SKILLS) <= names
    placebos = {skill: entry["placebo"] for skill, entry in load_placebo_map().items()}
    expected = {skill: entry["placebo"] for skill, entry in generate_placebo_map(out_path=None).items()}
    assert placebos == expected


def test_validate_case_skills_rejects_unknown_skill() -> None:
    from precept_bench.cases import validate_case_skills

    catalog = [{"name": "python-pro", "description": ""}]
    validate_case_skills([{"case_id": "ok", "skill": "python-pro", "expected_skill": "none"}], catalog)
    with pytest.raises(ValueError, match="gone-skill"):
        validate_case_skills([{"case_id": "c1", "skill": "gone-skill"}], catalog)
    with pytest.raises(ValueError, match="gone-skill"):
        validate_case_skills([{"case_id": "c2", "skill": "python-pro", "expected_skill": "gone-skill"}], catalog)


def test_cases_verify_command(capsys: pytest.CaptureFixture[str]) -> None:
    from precept_bench.cases import main

    assert main(["verify"]) == 0
    out = capsys.readouterr().out
    assert "test/ab: 756 cases" in out
    assert "test/routing: 215 cases" in out
