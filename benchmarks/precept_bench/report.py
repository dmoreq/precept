"""Blinded statistical reporting for H1-H4 and exploratory metrics."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from precept_bench.config import CORE_10_SKILLS, GATE_MIN_LIFT_PP, GATE_ROUTING_TOP1, SKILLS_DIR
from precept_bench.graders import _extract_json_object
from precept_bench.stats import (
    bh,
    cluster_bootstrap_ci,
    holm,
    noninferiority,
    paired_signflip_pvalue,
    skill_balanced_mean,
    wilson_ci,
)


def load_results(path: Path) -> list[dict[str, Any]]:
    """Read JSONL benchmark result records."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _is_test_incomplete(records: list[dict[str, Any]], expected_total: int | None) -> bool:
    is_test = any(r.get("split") == "test" for r in records)
    if not is_test:
        return False
    if expected_total is not None and len(records) < expected_total:
        return True
    return expected_total is None


def render_progress_only(records: list[dict[str, Any]], expected_total: int | None = None) -> str:
    """Blinded progress view (no arm comparisons)."""
    by_model_arm: Counter[tuple[str, str]] = Counter((str(r.get("model")), str(r.get("arm"))) for r in records)
    errors = sum(1 for r in records if r.get("error"))
    truncated = sum(1 for r in records if r.get("truncated"))
    target = str(expected_total) if expected_total is not None else "unknown"
    lines = [
        "# Blinded Benchmark Progress (Unblinding Blocked)",
        "",
        f"- Completed records: {len(records)} / {target}",
        f"- Errors: {errors} | Truncated: {truncated}",
        "",
        "| Model | Arm | Completed |",
        "| :--- | :--- | ---: |",
    ]
    for (model, arm), cnt in sorted(by_model_arm.items()):
        lines.append(f"| `{model}` | `{arm}` | {cnt} |")
    lines.append("\nPass `--unblind` only after all planned test calls are complete.")
    return "\n".join(lines)


def compute_routing_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute per-model and overall Top-1 accuracy with Wilson 95% CI."""
    routing = [r for r in records if r.get("arm") == "routing" and not r.get("error")]
    if not routing:
        return {"by_model": {}, "confusions": []}

    by_model: dict[str, list[bool]] = defaultdict(list)
    confusions: Counter[tuple[str, str]] = Counter()
    for rec in routing:
        model = str(rec.get("model", "unknown"))
        expected = str(rec.get("expected_skill") or rec.get("skill"))
        passed = bool(rec.get("all_pass", rec.get("passed")))
        by_model[model].append(passed)
        if not passed:
            obj = _extract_json_object(str(rec.get("response", "")))
            pred = str(obj.get("skill", "<invalid>")) if obj else "<invalid>"
            confusions[(expected, pred)] += 1

    model_summary: dict[str, dict[str, Any]] = {}
    for model, vals in sorted(by_model.items()):
        k, n = sum(vals), len(vals)
        lo, hi = wilson_ci(k, n)
        acc = k / n
        model_summary[model] = {
            "k": k,
            "n": n,
            "top1": acc,
            "ci_low": lo,
            "ci_high": hi,
            "gate_pass": acc >= GATE_ROUTING_TOP1,
        }
    return {
        "by_model": model_summary,
        "confusions": [{"expected": e, "predicted": p, "count": c} for (e, p), c in confusions.most_common(10)],
    }


def _is_unusable_ab_record(rec: dict[str, Any]) -> bool:
    """Return True if an AB record failed API/judge execution or is missing required judge results."""
    if rec.get("error") or rec.get("judge_error"):
        return True
    return bool(rec.get("judge_criteria")) and rec.get("judge") is None


def _paired_diffs(
    records: list[dict[str, Any]],
    arm_treat: str = "skill",
    arm_ctrl: str = "placebo",
) -> tuple[dict[str, list[dict[str, Any]]], int]:
    """Pair items by (model, case_id), excluding any (model, case_id) with errors or unjudged arms."""
    grouped: dict[tuple[str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
    for r in records:
        if r.get("arm") in ("bare", "agents", "placebo", "skill"):
            grouped[(str(r.get("model", "")), str(r["case_id"]))][str(r["arm"])] = r

    by_model: dict[str, list[dict[str, Any]]] = defaultdict(list)
    excluded = 0
    for (model, cid), arms in sorted(grouped.items()):
        if any(_is_unusable_ab_record(a) for a in arms.values()):
            excluded += 1
            continue
        if arm_treat not in arms or arm_ctrl not in arms:
            continue
        t_rec, c_rec = arms[arm_treat], arms[arm_ctrl]
        t_score = float(t_rec.get("score") if t_rec.get("score") is not None else (1.0 if t_rec.get("passed") else 0.0))
        c_score = float(c_rec.get("score") if c_rec.get("score") is not None else (1.0 if c_rec.get("passed") else 0.0))
        by_model[model].append(
            {
                "case_id": cid,
                "skill": str(t_rec["skill"]),
                "type": str(t_rec.get("type", "")),
                "diff": t_score - c_score,
            }
        )
    return by_model, excluded


def compute_h1_to_h4(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute confirmatory H1, H2, H3, H4 and exploratory summaries."""
    by_model_pairs, excluded = _paired_diffs(records, "skill", "placebo")
    models = sorted(by_model_pairs)

    # H1: package-wide skill-balanced mean(skill - placebo) per model, Holm across models
    h1_raw: list[dict[str, Any]] = []
    for m in models:
        rows = by_model_pairs[m]
        d = [r["diff"] for r in rows]
        skills = [r["skill"] for r in rows]
        counts = Counter(skills)
        weights = [1.0 / counts[sk] for sk in skills]
        eff = skill_balanced_mean(d, skills)
        pval = paired_signflip_pvalue(d, weights=weights)
        ci_lo, ci_hi = cluster_bootstrap_ci(d, skills)
        h1_raw.append({"model": m, "n_items": len(d), "n_skills": len(counts), "effect": eff, "p_raw": pval, "ci": (ci_lo, ci_hi)})
    h1_adj = holm([r["p_raw"] for r in h1_raw])
    for r, padj in zip(h1_raw, h1_adj):
        r["p_holm"] = padj
        r["sig"] = padj < 0.05

    # H2: Core 10 confirmatory (20 tests: 10 skills x 2 models, Holm)
    h2_raw: list[dict[str, Any]] = []
    for m in models:
        for sk in CORE_10_SKILLS:
            d = [r["diff"] for r in by_model_pairs[m] if r["skill"] == sk]
            if not d:
                continue
            eff = float(np.mean(d))
            pval = paired_signflip_pvalue(d)
            h2_raw.append({"model": m, "skill": sk, "n": len(d), "effect": eff, "p_raw": pval})
    h2_adj = holm([r["p_raw"] for r in h2_raw])
    for r, padj in zip(h2_raw, h2_adj):
        r["p_holm"] = padj
        r["effective"] = (padj < 0.05) and (r["effect"] * 100.0 >= GATE_MIN_LIFT_PP)

    # H4: Non-inferiority on healthy_guard (skill - agents > -0.05)
    guard_pairs, _ = _paired_diffs(records, "skill", "agents")
    guard_diffs = [r["diff"] for rows in guard_pairs.values() for r in rows if r["type"] == "healthy_guard"]
    h4 = noninferiority(guard_diffs) if guard_diffs else None

    # Exploratory: 18 non-core skills (BH q=0.10)
    non_core_raw: list[dict[str, Any]] = []
    core_set = set(CORE_10_SKILLS)
    for m in models:
        other_skills = sorted({r["skill"] for r in by_model_pairs[m] if r["skill"] not in core_set})
        for sk in other_skills:
            d = [r["diff"] for r in by_model_pairs[m] if r["skill"] == sk]
            if d:
                non_core_raw.append({"model": m, "skill": sk, "n": len(d), "effect": float(np.mean(d)), "p_raw": paired_signflip_pvalue(d)})
    if non_core_raw:
        qvals, rej = bh([r["p_raw"] for r in non_core_raw], q=0.10)
        for r, qv, rj in zip(non_core_raw, qvals, rej):
            r["q_bh"] = qv
            r["sig_bh"] = rj

    return {
        "excluded_items": excluded,
        "h1": h1_raw,
        "h2": h2_raw,
        "h3": compute_routing_metrics(records),
        "h4": h4,
        "exploratory_non_core": non_core_raw,
    }


def render_markdown_report(
    records: list[dict[str, Any]],
    unblind: bool = False,
    expected_total: int | None = None,
    require_judged: bool = False,
    skills_dir: Path = SKILLS_DIR,
) -> str:
    """Render blinded progress or full confirmatory report."""
    del skills_dir
    if not unblind and _is_test_incomplete(records, expected_total):
        return render_progress_only(records, expected_total=expected_total)
    if require_judged:
        unjudged = [
            r for r in records
            if r.get("arm") in ("bare", "agents", "placebo", "skill")
            and not r.get("error")
            and not r.get("judge_error")
            and r.get("judge_criteria")
            and r.get("judge") is None
        ]
        if unjudged:
            return f"# Judging Incomplete\n\n{len(unjudged)} AB record(s) still have `judge: null`. Run `precept_bench.judge` first."

    res = compute_h1_to_h4(records)
    lines = ["# Precept Skill Benchmark Report", "", f"- Excluded error items: {res['excluded_items']}", ""]

    if res["h1"]:
        lines.extend(["## H1 — Package-Wide Skill vs Placebo", "| Model | Skills | Items | Effect (pp) | 95% Cluster CI | p (Holm) | Sig |", "| :--- | ---: | ---: | ---: | :---: | ---: | :---: |"])
        for r in res["h1"]:
            ci_s = f"[{r['ci'][0]*100:+.1f}, {r['ci'][1]*100:+.1f}]"
            lines.append(f"| `{r['model']}` | {r['n_skills']} | {r['n_items']} | {r['effect']*100:+.1f} | {ci_s} | {r['p_holm']:.4f} | {'PASS' if r['sig'] else 'FAIL'} |")
        lines.append("")

    if res["h2"]:
        lines.extend(["## H2 — Core 10 Confirmatory (Holm)", "| Model | Skill | n | Lift vs Placebo (pp) | p (Holm) | Effective (>=+10pp & sig) |", "| :--- | :--- | ---: | ---: | ---: | :---: |"])
        for r in res["h2"]:
            lines.append(f"| `{r['model']}` | `{r['skill']}` | {r['n']} | {r['effect']*100:+.1f} | {r['p_holm']:.4f} | {'YES' if r['effective'] else 'NO'} |")
        lines.append("")

    if res["h3"]["by_model"]:
        lines.extend(["## H3 — Routing Top-1 Accuracy", "| Model | k/n | Top-1 | 95% Wilson CI | Gate (>=90%) |", "| :--- | ---: | ---: | :---: | :---: |"])
        for m, info in res["h3"]["by_model"].items():
            lines.append(f"| `{m}` | {info['k']}/{info['n']} | {info['top1']:.1%} | [{info['ci_low']:.1%}, {info['ci_high']:.1%}] | {'PASS' if info['gate_pass'] else 'FAIL'} |")
        lines.append("")

    if res["h4"] is not None:
        h4 = res["h4"]
        lines.extend([
            "## H4 — Healthy Guard Non-Inferiority (Skill vs Agents)",
            f"- Mean diff: {h4['mean']*100:+.2f} pp | 1-sided 95% CI low: {h4['ci_low_95_onesided']*100:+.2f} pp | Margin: {h4['margin']*100:+.1f} pp | **{'PASS' if h4['passed'] else 'FAIL'}**",
            "",
        ])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate benchmark report.")
    parser.add_argument("results_path", type=Path)
    parser.add_argument("-o", "--output", type=Path, default=None)
    parser.add_argument("--unblind", action="store_true", help="Allow unblinding split=test results")
    parser.add_argument(
        "--require-judged",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Refuse H1/H2/H4 if any AB record has judge=null (use --no-require-judged to override)",
    )
    parser.add_argument("--expected-total", type=int, default=None)
    args = parser.parse_args(argv)

    records = load_results(args.results_path)
    md = render_markdown_report(
        records,
        unblind=args.unblind,
        expected_total=args.expected_total,
        require_judged=args.require_judged,
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(md, encoding="utf-8")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
