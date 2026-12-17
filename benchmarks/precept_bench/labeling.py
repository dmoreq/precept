"""Phase D blinded human labeling sheet exporter and Cohen's kappa scorer."""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any

from precept_bench.stats import cohen_kappa


def export_labeling_sheet(
    judged_path: Path,
    out_csv: Path,
    out_key: Path,
    n_total: int = 150,
    seed: int = 20261216,
) -> int:
    """Export stratified blinded sample (arm and judge labels hidden) for human annotation."""
    rows = [
        json.loads(line)
        for line in judged_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    valid = [
        r
        for r in rows
        if r.get("arm") != "routing" and not r.get("error") and not r.get("judge_error") and r.get("judge")
    ]
    by_skill: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in valid:
        by_skill[str(r["skill"])].append(r)

    rng = random.Random(seed)
    skills = sorted(by_skill)
    per_skill = max(1, n_total // len(skills)) if skills else 0
    selected: list[dict[str, Any]] = []
    leftover: list[dict[str, Any]] = []

    for sk in skills:
        pool = list(by_skill[sk])
        rng.shuffle(pool)
        selected.extend(pool[:per_skill])
        leftover.extend(pool[per_skill:])

    if len(selected) < n_total and leftover:
        rng.shuffle(leftover)
        selected.extend(leftover[: n_total - len(selected)])

    rng.shuffle(selected)

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out_key.parent.mkdir(parents=True, exist_ok=True)
    key_map: dict[str, dict[str, Any]] = {}

    with out_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "sample_id",
                "skill",
                "case_id",
                "user_prompt",
                "candidate_response",
                "judge_criteria",
                "human_all_pass",
                "notes",
            ],
        )
        writer.writeheader()
        for idx, rec in enumerate(selected, 1):
            sid = f"S{idx:03d}"
            criteria_txt = "\n".join(
                f"{i + 1}. {c}" for i, c in enumerate(rec.get("judge_criteria") or [])
            )
            writer.writerow(
                {
                    "sample_id": sid,
                    "skill": rec["skill"],
                    "case_id": rec["case_id"],
                    "user_prompt": rec.get("user_prompt", ""),
                    "candidate_response": rec.get("response", ""),
                    "judge_criteria": criteria_txt,
                    "human_all_pass": "",
                    "notes": "",
                }
            )
            judge_items = rec.get("judge") or []
            key_map[sid] = {
                "arm": rec["arm"],
                "case_id": rec["case_id"],
                "skill": rec["skill"],
                "judge_all_pass": all(bool(j.get("passed")) for j in judge_items),
                "combined_all_pass": bool(rec.get("all_pass")),
                "judge_score": float(rec.get("score", 0.0) or 0.0),
            }

    out_key.write_text(json.dumps(key_map, indent=2), encoding="utf-8")
    return len(selected)


def score_labeling_sheet(sheet_csv: Path, key_json: Path) -> dict[str, Any]:
    """Compute Cohen's kappa between human_all_pass and blinded judge_all_pass."""
    key_map = json.loads(key_json.read_text(encoding="utf-8"))
    human_labels: list[int] = []
    judge_labels: list[int] = []
    tp = fp = tn = fn = 0

    with sheet_csv.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            raw = str(row.get("human_all_pass", "")).strip().lower()
            if raw not in {"0", "1", "true", "false", "pass", "fail"}:
                continue
            h = 1 if raw in {"1", "true", "pass"} else 0
            j = 1 if key_map[row["sample_id"]]["judge_all_pass"] else 0
            human_labels.append(h)
            judge_labels.append(j)
            if h == 1 and j == 1:
                tp += 1
            elif h == 0 and j == 1:
                fp += 1
            elif h == 0 and j == 0:
                tn += 1
            else:
                fn += 1

    if not human_labels:
        raise ValueError("No valid human_all_pass labels found (expected 0/1 or true/false)")

    kappa = cohen_kappa(human_labels, judge_labels)
    agree = (tp + tn) / len(human_labels)
    return {
        "n_labeled": len(human_labels),
        "agreement": agree,
        "cohen_kappa": kappa,
        "pass_gate_0_7": kappa >= 0.70,
        "tp_both_pass": tp,
        "tn_both_fail": tn,
        "fp_judge_only": fp,
        "fn_human_only": fn,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export and score Phase D human labeling sheets.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    exp = sub.add_parser("export")
    exp.add_argument("judged_path", type=Path)
    exp.add_argument("--out-csv", type=Path, default=Path("../.tmp/benchmarks/labeling/sheet.csv"))
    exp.add_argument("--out-key", type=Path, default=Path("../.tmp/benchmarks/labeling/key.json"))
    exp.add_argument("--n", type=int, default=150)
    exp.add_argument("--seed", type=int, default=20261216)

    sc = sub.add_parser("score")
    sc.add_argument("sheet_csv", type=Path)
    sc.add_argument("key_json", type=Path)

    args = parser.parse_args(argv)
    if args.cmd == "export":
        count = export_labeling_sheet(args.judged_path, args.out_csv, args.out_key, n_total=args.n, seed=args.seed)
        print(f"Exported {count} blinded samples -> {args.out_csv} (key: {args.out_key})")
        return 0

    res = score_labeling_sheet(args.sheet_csv, args.key_json)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
