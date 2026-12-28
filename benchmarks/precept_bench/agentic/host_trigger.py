"""Measure which skill Claude Code opens for a prompt, with the rules and skills installed as a user has them."""

from __future__ import annotations

import argparse
import json
import shutil
import threading
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from precept_bench.agentic import hosts
from precept_bench.agentic.skill_eval import NO_SKILL, format_metrics, load_trigger_cases, trigger_metrics
from precept_bench.config import CASES_DIR
from precept_bench.prompts import build_user_prompt

HOST = "claude"
OUT_ROOT = hosts.AGENTIC_DIR / "hosts-claude-trigger"
RUN_CAP = 66  # of the 160 approved starts; the coding runs have the other 94
TIMEOUT_S = 300
WORKERS = 2


def pick_cases() -> list[dict[str, Any]]:
    """The first positive dev prompt of each installed skill, and every dev prompt that needs no skill."""
    source = CASES_DIR / "dev" / "routing"
    left_out = hosts.HOSTS[HOST].skipped_skills
    positive = [case for case in load_trigger_cases(source, per_type=1, types=("positive",)) if case["skill"] not in left_out]
    return positive + [case for case in load_trigger_cases(source) if case["expected_skill"] == NO_SKILL]


def run_case(case: dict[str, Any], out_root: Path, work: Path) -> dict[str, Any]:
    """Run one prompt in an empty project. Repeat it once after a technical failure."""
    host, record = hosts.HOSTS[HOST], {}
    session = hosts.Session(work / host.folder / "q" / case["case_id"])
    empty = work / "empty-app"
    empty.mkdir(parents=True, exist_ok=True)
    for attempt in (1, 2):
        hosts.prepare_project(session, host, hosts.FULL, empty)
        (session.project / "app").rmdir()
        hosts.start_run(out_root / "runs.jsonl", HOST, f"{case['case_id']}/try{attempt}", RUN_CAP)
        usage = hosts.execute(HOST, session, build_user_prompt(case), host.model, TIMEOUT_S)
        opened = [name for name in usage["skills_opened"] if name in hosts.ALL_SKILLS]
        record = {**usage, "case_id": case["case_id"], "expected": case["expected_skill"], "attempt": attempt,
                  "skills_opened": opened, "other_skills": sorted(set(usage["skills_opened"]) - set(opened))}
        if not usage["infra_error"] or usage["quota"]:
            break
    if not record["quota"]:
        dest = out_root / case["case_id"]
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(session.root / "out.jsonl", dest / "out.jsonl")
        if record["infra_error"]:
            record["error"] = "technical failure"
        hosts._write_json(dest / "record.json", record)
    return record


def run_all(cases: Sequence[dict[str, Any]], out_root: Path = OUT_ROOT, work: Path = hosts.WORK_DIR) -> str:
    """Run the cases that have no record yet. Return why it stopped."""
    stop = threading.Event()
    reasons: list[str] = []

    def one(case: dict[str, Any]) -> None:
        if stop.is_set() or (out_root / case["case_id"] / "record.json").exists():
            return
        try:
            record = run_case(case, out_root, work)
            reason = "usage limit" if record["quota"] else hosts.respect_limits(record["limits"])
        except hosts.RunCapReached as exc:
            record, reason = {"skills_opened": []}, str(exc)
        print(f"{case['case_id']}: expected {case['expected_skill']}, opened {record['skills_opened']}", flush=True)
        if reason:
            reasons.append(reason)
            stop.set()

    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(one, cases))
    return reasons[0] if reasons else "complete"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "report"))
    parser.add_argument("--execute", action="store_true", help="start Claude Code; without it, print the plan only")
    args = parser.parse_args(argv)
    if args.command == "run":
        cases = pick_cases()
        print(f"{len(cases)} prompts; cap {RUN_CAP} starts. Pass --execute to run.")
        if args.execute:
            print(run_all(cases))
        return
    records = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(OUT_ROOT.glob("*/record.json"))]
    print(format_metrics("Claude Code", trigger_metrics(records)))


if __name__ == "__main__":
    main()
