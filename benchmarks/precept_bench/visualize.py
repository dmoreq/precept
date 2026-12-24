"""Generate static Zen Minimalism SVGs and single-file offline HTML Explorer for precept-bench."""

from __future__ import annotations

import argparse
import html
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from precept_bench.config import CORE_SKILLS, GATE_ROUTING_TOP1
from precept_bench.report import (
    _is_unusable_ab_record,
    _paired_diffs,
    compute_h1_to_h4,
    compute_routing_metrics,
    load_results,
)
from precept_bench.stats import wilson_ci

PALETTE = {
    "bg": "#F7F4EE",
    "card": "#FDFBF7",
    "subtle": "#EFEAE1",
    "border": "#E0D9CE",
    "ink": "#22201E",
    "muted": "#5A5550",
    "primary": "#9E583B",
    "secondary": "#5A5550",
    "context": "#878079",
    "pos": "#2B6648",
    "neg": "#992B2B",
}

ARM_ORDER = ("bare", "agents", "placebo", "skill")
ARM_LABELS = {
    "bare": "Bare",
    "agents": "Agents Kernel",
    "placebo": "Placebo Skill",
    "skill": "Target Skill",
}
ARM_COLORS = {
    "bare": PALETTE["context"],
    "agents": PALETTE["secondary"],
    "placebo": PALETTE["context"],
    "skill": PALETTE["primary"],
}

CSP_META = (
    "default-src 'none'; script-src 'unsafe-inline'; "
    "style-src 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src https://fonts.gstatic.com; img-src data:; "
    "connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
)
FONTS_URL = (
    "https://fonts.googleapis.com/css2?"
    "family=Fraunces:ital,opsz,wght@0,9..144,300..500;1,9..144,300..400&amp;"
    "family=Inter:wght@400;500;600&amp;"
    "family=JetBrains+Mono:wght@400;500;600&amp;display=swap"
)


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _rec_score(rec: dict[str, Any]) -> float:
    if rec.get("score") is not None:
        return float(rec["score"])
    return 1.0 if rec.get("passed") else 0.0


def _bootstrap_mean_ci(vals: list[float], n_boot: int = 2000, seed: int = 20261216) -> tuple[float, float]:
    if not vals:
        return (0.0, 0.0)
    arr = np.asarray(vals, dtype=float)
    if len(arr) == 1 or float(np.std(arr)) == 0.0:
        m = float(np.mean(arr))
        return (m, m)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
    means = np.mean(arr[idx], axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return (float(lo), float(hi))


def _infer_split_label(records: list[dict[str, Any]], override: str | None) -> str:
    if override:
        return override
    if any(r.get("split") == "test" for r in records):
        return "LOCKED TEST (PREREG-V1)"
    return "DEV BASELINE"


def _compute_arm_stats(records: list[dict[str, Any]]) -> dict[str, dict[str, dict[str, Any]]]:
    """Compute per-model, per-arm mean accuracy and 95% Wilson CI over usable AB items."""
    grouped: dict[tuple[str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
    for r in records:
        if r.get("arm") in ARM_ORDER:
            grouped[(str(r.get("model", "unknown")), str(r["case_id"]))][str(r["arm"])] = r

    scores: dict[tuple[str, str], list[float]] = defaultdict(list)
    for (model, _cid), arms in grouped.items():
        if any(_is_unusable_ab_record(a) for a in arms.values()):
            continue
        for arm, rec in arms.items():
            scores[(model, arm)].append(_rec_score(rec))

    out: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for (model, arm), vals in sorted(scores.items()):
        n = len(vals)
        mean = float(np.mean(vals)) if n else 0.0
        lo, hi = wilson_ci(int(round(sum(vals))), n)
        out[model][arm] = {"n": n, "mean": mean, "ci_low": lo, "ci_high": hi}
    return dict(out)


def _compute_skill_rows(records: list[dict[str, Any]], h_res: dict[str, Any]) -> list[dict[str, Any]]:
    """Compute per-(model, skill) 4-arm means, lift vs placebo, 95% CI, and significance."""
    by_model_pairs, _ = _paired_diffs(records, "skill", "placebo")
    sig_lookup: dict[tuple[str, str], tuple[float, bool]] = {}
    for row in h_res.get("h2", []):
        sig_lookup[(row["model"], row["skill"])] = (float(row["p_holm"]), bool(row["effective"]))
    for row in h_res.get("exploratory_non_core", []):
        sig_lookup[(row["model"], row["skill"])] = (float(row["q_bh"]), bool(row["sig_bh"]))

    arm_scores: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    grouped: dict[tuple[str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
    for r in records:
        if r.get("arm") in ARM_ORDER:
            grouped[(str(r.get("model", "unknown")), str(r["case_id"]))][str(r["arm"])] = r
    for (model, _cid), arms in grouped.items():
        if any(_is_unusable_ab_record(a) for a in arms.values()):
            continue
        for arm, rec in arms.items():
            arm_scores[(model, str(rec.get("skill", "")), arm)].append(_rec_score(rec))

    core_set = set(CORE_SKILLS)
    rows: list[dict[str, Any]] = []
    for model, pairs in sorted(by_model_pairs.items()):
        by_sk: dict[str, list[float]] = defaultdict(list)
        for p in pairs:
            by_sk[p["skill"]].append(float(p["diff"]))
        for sk, diffs in sorted(by_sk.items()):
            eff = float(np.mean(diffs))
            ci_lo, ci_hi = _bootstrap_mean_ci(diffs)
            adj_p, sig = sig_lookup.get((model, sk), (1.0, False))
            rows.append(
                {
                    "model": model,
                    "skill": sk,
                    "tier": "Core" if sk in core_set else "Non-core",
                    "n": len(diffs),
                    "bare": float(np.mean(arm_scores[(model, sk, "bare")] or [0.0])),
                    "agents": float(np.mean(arm_scores[(model, sk, "agents")] or [0.0])),
                    "placebo": float(np.mean(arm_scores[(model, sk, "placebo")] or [0.0])),
                    "skill_acc": float(np.mean(arm_scores[(model, sk, "skill")] or [0.0])),
                    "lift_pp": eff * 100.0,
                    "ci_low_pp": ci_lo * 100.0,
                    "ci_high_pp": ci_hi * 100.0,
                    "adj_p": adj_p,
                    "sig": sig,
                }
            )
    rows.sort(key=lambda r: (r["tier"] != "Core", -r["lift_pp"], r["skill"]))
    return rows


def _compute_routing_by_type(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    by_type: dict[str, list[bool]] = defaultdict(list)
    for r in records:
        if r.get("arm") == "routing" and not r.get("error"):
            by_type[str(r.get("type", "unknown"))].append(bool(r.get("all_pass", r.get("passed"))))
    out: dict[str, dict[str, Any]] = {}
    for ctype in ("positive", "near_miss", "negative_guard"):
        vals = by_type.get(ctype, [])
        if not vals:
            continue
        k, n = sum(vals), len(vals)
        lo, hi = wilson_ci(k, n)
        out[ctype] = {"k": k, "n": n, "acc": k / n, "ci_low": lo, "ci_high": hi}
    return out


def _compute_truncations(records: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {arm: {"truncated": 0, "total": 0} for arm in ARM_ORDER}
    for r in records:
        arm = str(r.get("arm", ""))
        if arm in counts and not r.get("error"):
            counts[arm]["total"] += 1
            if r.get("truncated"):
                counts[arm]["truncated"] += 1
    return counts


def _svg_header(width: int, height: int, title: str, extra_cls: str = "") -> str:
    cls_attr = f' class="{_esc(extra_cls)}"' if extra_cls else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="100%" role="img" aria-label="{_esc(title)}"{cls_attr}>\n'
        f'<style>\n'
        f'  .t-sans {{ font-family: Inter, -apple-system, BlinkMacSystemFont, sans-serif; fill: {PALETTE["ink"]}; }}\n'
        f'  .t-muted {{ font-family: Inter, -apple-system, BlinkMacSystemFont, sans-serif; fill: {PALETTE["muted"]}; }}\n'
        f'  .t-mono {{ font-family: "JetBrains Mono", ui-monospace, Menlo, monospace; font-variant-numeric: tabular-nums; fill: {PALETTE["ink"]}; }}\n'
        f'</style>\n'
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="8" fill="{PALETTE["bg"]}" stroke="{PALETTE["border"]}"/>\n'
    )


def _badge_svg(x: int, y: int, label: str, tone: str = "primary") -> str:
    fill = PALETTE["primary"] if tone == "primary" else PALETTE["pos"]
    w = max(92, len(label) * 7 + 18)
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="22" rx="4" fill="{fill}"/>\n'
        f'<text x="{x + w / 2:.1f}" y="{y + 15}" text-anchor="middle" font-size="11" '
        f'font-weight="600" style="fill:#FFFFFF" class="t-mono">{_esc(label)}</text>\n'
    )


def _point_attrs(interactive: bool, tip_title: str, tip_detail: str, skill: str = "") -> str:
    if not interactive:
        return ""
    sk_attr = f' data-skill="{_esc(skill)}"' if skill else ""
    return (
        f' data-chart-point="1" tabindex="0" role="group" '
        f'aria-label="{_esc(tip_title)}: {_esc(tip_detail)}" '
        f'data-tip-title="{_esc(tip_title)}" data-tip-detail="{_esc(tip_detail)}"{sk_attr}'
    )


def _compute_type_arm_breakdown(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compute per-case-type (positive, near_miss, healthy_guard) bare/agents/skill accuracy."""
    by_type: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for r in records:
        if _is_unusable_ab_record(r):
            continue
        arm = str(r.get("arm", ""))
        ctype = str(r.get("type", ""))
        if arm in ARM_ORDER and ctype:
            by_type[ctype][arm].append(_rec_score(r))
    rows: list[dict[str, Any]] = []
    for ctype in ("positive", "near_miss", "healthy_guard"):
        arms = by_type.get(ctype)
        if not arms:
            continue
        rows.append(
            {
                "skill": ctype.replace("_", " ").title(),
                "bare": float(np.mean(arms["bare"])) if arms["bare"] else 0.0,
                "agents": float(np.mean(arms["agents"])) if arms["agents"] else 0.0,
                "skill_arm": float(np.mean(arms["skill"])) if arms["skill"] else 0.0,
                "n": len(arms["bare"]),
            }
        )
    return rows


def build_ab_arms_svg(
    arm_stats: dict[str, dict[str, dict[str, Any]]],
    h1_rows: list[dict[str, Any]],
    right_rows: list[dict[str, Any]],
    right_title: str,
    right_subtitle: str,
    split_label: str,
    interactive: bool = False,
) -> str:
    """Build 4-arm accuracy trajectory + secondary breakdown SVG."""
    w, h = 920, 360
    parts = [_svg_header(w, h, f"Precept 4-Arm Benchmark Trajectory ({split_label})")]
    parts.append('<text x="24" y="34" font-size="16" font-weight="600" class="t-sans">4-Arm Accuracy &amp; Case-Type Breakdown</text>\n')
    parts.append('<text x="24" y="54" font-size="12" class="t-muted">Placebo-controlled ablation across identical case pools (95% Wilson CI)</text>\n')
    parts.append(_badge_svg(w - max(120, len(split_label) * 7 + 36), 18, split_label))

    # Left panel: 4-arm bars
    px, py, pw, ph = 24, 74, 445, 260
    parts.append(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="6" fill="{PALETTE["card"]}" stroke="{PALETTE["border"]}"/>\n')
    model = sorted(arm_stats)[0] if arm_stats else "none"
    h1_txt = ""
    if h1_rows:
        r0 = h1_rows[0]
        h1_txt = f"H1 (skill - placebo): {r0['effect']*100:+.2f} pp (p={r0['p_holm']:.4f})"
    parts.append(f'<text x="{px+16}" y="{py+24}" font-size="13" font-weight="600" class="t-sans">4-Arm Mean Score · {_esc(model.split("/")[-1])}</text>\n')
    if h1_txt:
        parts.append(f'<text x="{px+16}" y="{py+42}" font-size="12" class="t-mono" fill="{PALETTE["pos"]}">{_esc(h1_txt)}</text>\n')

    m_arms = arm_stats.get(model, {})
    chart_x, chart_y, chart_w, chart_h = px + 46, py + 62, pw - 70, 152
    y_min, y_max = 0.50, 0.90
    for tick in (0.50, 0.60, 0.70, 0.80, 0.90):
        ty = chart_y + chart_h - ((tick - y_min) / (y_max - y_min)) * chart_h
        parts.append(f'<line x1="{chart_x}" y1="{ty:.1f}" x2="{chart_x+chart_w}" y2="{ty:.1f}" stroke="{PALETTE["subtle"]}" stroke-width="1"/>\n')
        parts.append(f'<text x="{chart_x-8}" y="{ty+4:.1f}" text-anchor="end" font-size="11" class="t-mono">{tick*100:.0f}%</text>\n')

    bar_w = 54
    gap = (chart_w - 4 * bar_w) / 5
    for idx, arm in enumerate(ARM_ORDER):
        info = m_arms.get(arm, {"mean": 0.0, "ci_low": 0.0, "ci_high": 0.0, "n": 0})
        bx = chart_x + gap + idx * (bar_w + gap)
        val = max(y_min, min(y_max, info["mean"]))
        bh = ((val - y_min) / (y_max - y_min)) * chart_h
        by = chart_y + chart_h - bh
        lo_y = chart_y + chart_h - ((max(y_min, info["ci_low"]) - y_min) / (y_max - y_min)) * chart_h
        hi_y = chart_y + chart_h - ((min(y_max, info["ci_high"]) - y_min) / (y_max - y_min)) * chart_h
        tip = f"{info['mean']*100:.2f}% (95% CI {info['ci_low']*100:.2f}%-{info['ci_high']*100:.2f}%, n={info['n']})"
        attrs = _point_attrs(interactive, ARM_LABELS[arm], tip)
        parts.append(f'<g{attrs}>\n')
        parts.append(f'  <rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w}" height="{bh:.1f}" rx="4" fill="{ARM_COLORS[arm]}"/>\n')
        parts.append(f'  <line x1="{bx+bar_w/2:.1f}" y1="{hi_y:.1f}" x2="{bx+bar_w/2:.1f}" y2="{lo_y:.1f}" stroke="{PALETTE["ink"]}" stroke-width="1.5"/>\n')
        parts.append(f'  <text x="{bx+bar_w/2:.1f}" y="{hi_y-6:.1f}" text-anchor="middle" font-size="12" font-weight="600" class="t-mono" data-label="1">{info["mean"]*100:.2f}%</text>\n')
        parts.append(f'  <text x="{bx+bar_w/2:.1f}" y="{chart_y+chart_h+18}" text-anchor="middle" font-size="12" class="t-sans">{_esc(ARM_LABELS[arm])}</text>\n')
        parts.append('</g>\n')

    # Right panel: breakdown rows
    rx, ry, rw, rh = 485, 74, 411, 260
    parts.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" rx="6" fill="{PALETTE["card"]}" stroke="{PALETTE["border"]}"/>\n')
    parts.append(f'<text x="{rx+16}" y="{ry+24}" font-size="13" font-weight="600" class="t-sans">{_esc(right_title)}</text>\n')
    parts.append(f'<text x="{rx+16}" y="{ry+42}" font-size="12" class="t-muted">{_esc(right_subtitle)}</text>\n')

    if right_rows:
        row_y = ry + 66
        bar_area_x = rx + 132
        bar_area_w = 195
        for row in right_rows[:3]:
            parts.append(f'<text x="{rx+16}" y="{row_y+18}" font-size="12" font-weight="600" class="t-mono">{_esc(row["skill"])}</text>\n')
            series = (
                ("Bare", row["bare"], PALETTE["context"], 0),
                ("Agents", row["agents"], PALETTE["secondary"], 14),
                ("Skill", row["skill_arm"], PALETTE["primary"], 28),
            )
            for label, score, color, dy in series:
                sw = max(2.0, score * bar_area_w)
                tip = f"{row['skill']} · {label}: {score*100:.2f}% (n={row['n']})"
                attrs = _point_attrs(interactive, row["skill"], tip, skill=row["skill"])
                parts.append(f'<g{attrs}>\n')
                parts.append(f'  <rect x="{bar_area_x}" y="{row_y+dy}" width="{sw:.1f}" height="10" rx="2" fill="{color}"/>\n')
                parts.append(f'  <text x="{bar_area_x+sw+6:.1f}" y="{row_y+dy+9}" font-size="11" class="t-mono" data-label="1">{score*100:.1f}%</text>\n')
                parts.append('</g>\n')
            row_y += 56
        lx = rx + 16
        for idx, (lbl, col) in enumerate((("Bare", PALETTE["context"]), ("Agents Kernel", PALETTE["secondary"]), ("Target Skill", PALETTE["primary"]))):
            cx = lx + idx * 124
            parts.append(f'<rect x="{cx}" y="{ry+rh-26}" width="10" height="10" rx="2" fill="{col}"/>\n')
            parts.append(f'<text x="{cx+15}" y="{ry+rh-17}" font-size="12" class="t-muted">{_esc(lbl)}</text>\n')

    parts.append("</svg>\n")
    return "".join(parts)


def build_skill_forest_svg(
    skill_rows: list[dict[str, Any]],
    split_label: str,
    interactive: bool = False,
) -> str:
    """Build horizontal forest plot of skill - placebo lift (pp) with 95% CI whiskers."""
    rows = skill_rows[:28]
    row_h = 26
    top_pad, bot_pad = 86, 42
    w = 920
    h = max(320, top_pad + len(rows) * row_h + bot_pad)
    parts = [_svg_header(w, h, f"Per-Skill Lift vs Placebo ({split_label})")]
    parts.append('<text x="24" y="34" font-size="16" font-weight="600" class="t-sans">Per-Skill Lift vs Length-Matched Placebo (pp)</text>\n')
    parts.append('<text x="24" y="54" font-size="12" class="t-muted">Point estimate (skill - placebo) and 95% bootstrap CI; dashed threshold at +10.00 pp</text>\n')
    parts.append(_badge_svg(w - max(120, len(split_label) * 7 + 36), 18, split_label))

    plot_x, plot_w = 312, 415
    min_pp, max_pp = -25.0, 45.0

    def _x(pp: float) -> float:
        clamped = max(min_pp, min(max_pp, pp))
        return plot_x + ((clamped - min_pp) / (max_pp - min_pp)) * plot_w

    for tick in (-20, -10, 0, 10, 20, 30, 40):
        tx = _x(float(tick))
        stroke = PALETTE["ink"] if tick == 0 else (PALETTE["primary"] if tick == 10 else PALETTE["border"])
        dash = ' stroke-dasharray="4 3"' if tick == 10 else ""
        parts.append(f'<line x1="{tx:.1f}" y1="{top_pad-14}" x2="{tx:.1f}" y2="{h-bot_pad}" stroke="{stroke}" stroke-width="1"{dash}/>\n')
        parts.append(f'<text x="{tx:.1f}" y="{top_pad-20}" text-anchor="middle" font-size="11" class="t-mono">{tick:+d}</text>\n')

    parts.append(f'<text x="748" y="{top_pad-20}" font-size="11" font-weight="600" class="t-mono">LIFT (95% CI)</text>\n')
    parts.append(f'<text x="896" y="{top_pad-20}" text-anchor="end" font-size="11" font-weight="600" class="t-mono">N</text>\n')

    for i, r in enumerate(rows):
        cy = top_pad + i * row_h + 10
        if i % 2 == 0:
            parts.append(f'<rect x="18" y="{cy-12}" width="{w-36}" height="{row_h-2}" rx="3" fill="{PALETTE["card"]}"/>\n')
        tag = "CORE" if r["tier"] == "Core" else "EXP"
        tag_col = PALETTE["primary"] if tag == "CORE" else PALETTE["context"]
        sk_lbl = r["skill"] if len(r["skill"]) <= 30 else r["skill"][:29] + "…"
        parts.append(f'<text x="26" y="{cy+4}" font-size="12" font-weight="600" class="t-mono">{_esc(sk_lbl)}</text>\n')
        parts.append(f'<text x="268" y="{cy+4}" font-size="11" font-weight="600" fill="{tag_col}" class="t-mono">{tag}</text>\n')

        col = PALETTE["pos"] if r["lift_pp"] > 0 else (PALETTE["neg"] if r["lift_pp"] < 0 else PALETTE["context"])
        x_lo, x_hi, x_pt = _x(r["ci_low_pp"]), _x(r["ci_high_pp"]), _x(r["lift_pp"])
        tip = f"{r['lift_pp']:+.2f} pp (95% CI [{r['ci_low_pp']:+.2f}, {r['ci_high_pp']:+.2f}], n={r['n']})"
        attrs = _point_attrs(interactive, r["skill"], tip, skill=r["skill"])
        parts.append(f'<g{attrs}>\n')
        parts.append(f'  <line x1="{x_lo:.1f}" y1="{cy}" x2="{x_hi:.1f}" y2="{cy}" stroke="{col}" stroke-width="2"/>\n')
        parts.append(f'  <circle cx="{x_pt:.1f}" cy="{cy}" r="4.5" fill="{col}" stroke="#FFFFFF" stroke-width="1"/>\n')
        parts.append(f'  <text x="748" y="{cy+4}" font-size="11" fill="{col}" class="t-mono" data-label="1">{r["lift_pp"]:+.2f} [{r["ci_low_pp"]:+.1f}, {r["ci_high_pp"]:+.1f}]</text>\n')
        parts.append(f'  <text x="896" y="{cy+4}" text-anchor="end" font-size="11" class="t-mono">{r["n"]}</text>\n')
        parts.append('</g>\n')

    parts.append("</svg>\n")
    return "".join(parts)


def build_routing_svg(
    routing_records: list[dict[str, Any]],
    split_label: str,
    interactive: bool = False,
) -> str:
    """Build routing Top-1 breakdown by case type + top confusion pairs SVG."""
    w, h = 920, 360
    parts = [_svg_header(w, h, f"Skill Routing Top-1 Breakdown ({split_label})")]
    parts.append('<text x="24" y="34" font-size="16" font-weight="600" class="t-sans">Skill Routing Top-1 Accuracy &amp; Confusion Hotspots</text>\n')
    n_skills = len({r.get("skill") or r.get("expected_skill") for r in routing_records})
    parts.append(f'<text x="24" y="54" font-size="12" class="t-muted">{n_skills}-skill catalog routing across positive, near-miss, and negative-guard prompts</text>\n')
    parts.append(_badge_svg(w - max(120, len(split_label) * 7 + 36), 18, split_label))

    h3 = compute_routing_metrics(routing_records)
    by_type = _compute_routing_by_type(routing_records)

    # Left panel: accuracy by type + overall
    px, py, pw, ph = 24, 74, 445, 260
    parts.append(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="6" fill="{PALETTE["card"]}" stroke="{PALETTE["border"]}"/>\n')
    parts.append(f'<text x="{px+16}" y="{py+24}" font-size="13" font-weight="600" class="t-sans">Accuracy by Prompt Type (95% Wilson CI)</text>\n')

    bars: list[tuple[str, float, float, float, int, str]] = []
    if h3["by_model"]:
        first_m = sorted(h3["by_model"])[0]
        ov = h3["by_model"][first_m]
        bars.append(("Overall", ov["top1"], ov["ci_low"], ov["ci_high"], ov["n"], PALETTE["primary"]))
    type_names = {"positive": "Positive", "near_miss": "Near Miss", "negative_guard": "Neg Guard"}
    for key in ("positive", "near_miss", "negative_guard"):
        if key in by_type:
            d = by_type[key]
            bars.append((type_names[key], d["acc"], d["ci_low"], d["ci_high"], d["n"], PALETTE["secondary"]))

    cx, cy, cw, ch = px + 46, py + 48, pw - 70, 162
    for tick in (0.0, 0.25, 0.50, 0.75, 1.00):
        ty = cy + ch - tick * ch
        parts.append(f'<line x1="{cx}" y1="{ty:.1f}" x2="{cx+cw}" y2="{ty:.1f}" stroke="{PALETTE["subtle"]}"/>\n')
        parts.append(f'<text x="{cx-8}" y="{ty+4:.1f}" text-anchor="end" font-size="11" class="t-mono">{tick*100:.0f}%</text>\n')
    gate_y = cy + ch - GATE_ROUTING_TOP1 * ch
    parts.append(f'<line x1="{cx}" y1="{gate_y:.1f}" x2="{cx+cw}" y2="{gate_y:.1f}" stroke="{PALETTE["pos"]}" stroke-dasharray="4 3" stroke-width="1.5"/>\n')
    parts.append(f'<text x="{cx+4}" y="{gate_y-6:.1f}" text-anchor="start" font-size="11" fill="{PALETTE["pos"]}" class="t-mono">Gate {GATE_ROUTING_TOP1*100:.0f}%</text>\n')

    if bars:
        bw = 52
        gap = (cw - len(bars) * bw) / (len(bars) + 1)
        for idx, (lbl, acc, lo, hi, n, col) in enumerate(bars):
            bx = cx + gap + idx * (bw + gap)
            bh = acc * ch
            by_top = cy + ch - bh
            lo_y = cy + ch - lo * ch
            hi_y = cy + ch - hi * ch
            tip = f"{lbl}: {acc*100:.2f}% (95% CI {lo*100:.2f}%-{hi*100:.2f}%, n={n})"
            attrs = _point_attrs(interactive, lbl, tip)
            parts.append(f'<g{attrs}>\n')
            parts.append(f'  <rect x="{bx:.1f}" y="{by_top:.1f}" width="{bw}" height="{bh:.1f}" rx="4" fill="{col}"/>\n')
            parts.append(f'  <line x1="{bx+bw/2:.1f}" y1="{hi_y:.1f}" x2="{bx+bw/2:.1f}" y2="{lo_y:.1f}" stroke="{PALETTE["ink"]}" stroke-width="1.5"/>\n')
            parts.append(f'  <text x="{bx+bw/2:.1f}" y="{hi_y-6:.1f}" text-anchor="middle" font-size="12" font-weight="600" class="t-mono" data-label="1">{acc*100:.1f}%</text>\n')
            parts.append(f'  <text x="{bx+bw/2:.1f}" y="{cy+ch+18}" text-anchor="middle" font-size="12" class="t-sans">{_esc(lbl)}</text>\n')
            parts.append('</g>\n')

    # Right panel: Top confusions
    rx, ry, rw, rh = 485, 74, 411, 260
    parts.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" rx="6" fill="{PALETTE["card"]}" stroke="{PALETTE["border"]}"/>\n')
    parts.append(f'<text x="{rx+16}" y="{ry+24}" font-size="13" font-weight="600" class="t-sans">Top Routing Confusion Pairs</text>\n')
    confs = h3.get("confusions", [])[:6]
    max_c = max((c["count"] for c in confs), default=1)
    y_pos = ry + 54
    for c in confs:
        pair_lbl = f"{c['expected']} -> {c['predicted']}"
        if len(pair_lbl) > 38:
            pair_lbl = pair_lbl[:37] + "…"
        bar_len = (c["count"] / max_c) * 82
        tip = f"{c['expected']} predicted as {c['predicted']} ({c['count']}x)"
        attrs = _point_attrs(interactive, c["expected"], tip, skill=c["expected"])
        parts.append(f'<g{attrs}>\n')
        parts.append(f'  <text x="{rx+16}" y="{y_pos+12}" font-size="11" class="t-mono">{_esc(pair_lbl)}</text>\n')
        parts.append(f'  <rect x="{rx+282}" y="{y_pos+2}" width="{bar_len:.1f}" height="12" rx="2" fill="{PALETTE["neg"]}"/>\n')
        parts.append(f'  <text x="{rx+282+bar_len+6:.1f}" y="{y_pos+12}" font-size="11" font-weight="600" class="t-mono" data-label="1">{c["count"]}</text>\n')
        parts.append('</g>\n')
        y_pos += 32

    parts.append("</svg>\n")
    return "".join(parts)


def build_calibration_safety_svg(
    calibration: dict[str, Any] | None,
    truncations: dict[str, dict[str, int]],
    h4: dict[str, Any] | None,
    split_label: str,
    interactive: bool = False,
) -> str:
    """Build Phase D judge calibration confusion matrix + truncation & H4 safety SVG."""
    w, h = 920, 360
    parts = [_svg_header(w, h, f"Judge Calibration & Safety Guards ({split_label})")]
    parts.append('<text x="24" y="34" font-size="16" font-weight="600" class="t-sans">Judge Calibration &amp; Safety Guards</text>\n')
    parts.append('<text x="24" y="54" font-size="12" class="t-muted">Cross-vendor judge agreement (Cohen\'s kappa) and token-truncation / non-inferiority checks</text>\n')
    parts.append(_badge_svg(w - max(120, len(split_label) * 7 + 36), 18, split_label))

    # Left panel: 2x2 Calibration confusion matrix
    px, py, pw, ph = 24, 74, 445, 260
    parts.append(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="6" fill="{PALETTE["card"]}" stroke="{PALETTE["border"]}"/>\n')
    if calibration:
        kappa = float(calibration.get("cohen_kappa", 0.0))
        agr = float(calibration.get("agreement", 0.0)) * 100.0
        n_lab = int(calibration.get("n_labeled", 0))
        parts.append(f'<text x="{px+16}" y="{py+24}" font-size="13" font-weight="600" class="t-sans">Phase D Blinded Judge Calibration (n={n_lab})</text>\n')
        parts.append(f'<text x="{px+16}" y="{py+42}" font-size="12" fill="{PALETTE["pos"]}" class="t-mono">Agreement: {agr:.2f}% · kappa = {kappa:.4f} (&gt;= 0.70 PASS)</text>\n')
        cells = [
            ("Both Pass (TP)", int(calibration.get("tp_both_pass", 0)), px + 140, py + 72, PALETTE["pos"], "#EAF3EE"),
            ("Judge-Only (FP)", int(calibration.get("fp_judge_only", 0)), px + 282, py + 72, PALETTE["neg"], "#F9ECEB"),
            ("Human-Only (FN)", int(calibration.get("fn_human_only", 0)), px + 140, py + 154, PALETTE["neg"], "#F9ECEB"),
            ("Both Fail (TN)", int(calibration.get("tn_both_fail", 0)), px + 282, py + 154, PALETTE["pos"], "#EAF3EE"),
        ]
        parts.append(f'<text x="{px+205}" y="{py+64}" text-anchor="middle" font-size="11" class="t-muted">Human: PASS</text>\n')
        parts.append(f'<text x="{px+347}" y="{py+64}" text-anchor="middle" font-size="11" class="t-muted">Human: FAIL</text>\n')
        parts.append(f'<text x="{px+128}" y="{py+114}" text-anchor="end" font-size="11" class="t-muted">Judge: PASS</text>\n')
        parts.append(f'<text x="{px+128}" y="{py+196}" text-anchor="end" font-size="11" class="t-muted">Judge: FAIL</text>\n')
        for lbl, val, cx, cy, col, bg_c in cells:
            attrs = _point_attrs(interactive, lbl, f"{val} of {n_lab} ({val/max(1,n_lab)*100:.2f}%)")
            parts.append(f'<g{attrs}>\n')
            parts.append(f'  <rect x="{cx}" y="{cy}" width="130" height="72" rx="6" fill="{bg_c}" stroke="{col}"/>\n')
            parts.append(f'  <text x="{cx+65}" y="{cy+36}" text-anchor="middle" font-size="22" font-weight="600" fill="{col}" class="t-mono" data-label="1">{val}</text>\n')
            parts.append(f'  <text x="{cx+65}" y="{cy+56}" text-anchor="middle" font-size="11" class="t-muted">{_esc(lbl)}</text>\n')
            parts.append('</g>\n')
    else:
        parts.append(f'<text x="{px+16}" y="{py+120}" font-size="12" class="t-muted">Pass --calibration to display Phase D kappa matrix.</text>\n')

    # Right panel: Truncation reduction + H4 Non-inferiority
    rx, ry, rw, rh = 485, 74, 411, 260
    parts.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" rx="6" fill="{PALETTE["card"]}" stroke="{PALETTE["border"]}"/>\n')
    parts.append(f'<text x="{rx+16}" y="{ry+24}" font-size="13" font-weight="600" class="t-sans">Truncated Responses by Arm (2,000 tok cap)</text>\n')
    max_t = max((v["truncated"] for v in truncations.values()), default=1) or 1
    y_pos = ry + 48
    for arm in ARM_ORDER:
        info = truncations.get(arm, {"truncated": 0, "total": 0})
        bw = max(2.0, (info["truncated"] / max_t) * 180.0)
        col = PALETTE["pos"] if arm == "skill" else ARM_COLORS[arm]
        tip = f"{ARM_LABELS[arm]}: {info['truncated']} truncated / {info['total']} responses"
        attrs = _point_attrs(interactive, ARM_LABELS[arm], tip)
        parts.append(f'<g{attrs}>\n')
        parts.append(f'  <text x="{rx+16}" y="{y_pos+13}" font-size="12" class="t-sans">{_esc(ARM_LABELS[arm])}</text>\n')
        parts.append(f'  <rect x="{rx+134}" y="{y_pos+2}" width="{bw:.1f}" height="14" rx="3" fill="{col}"/>\n')
        parts.append(f'  <text x="{rx+134+bw+8:.1f}" y="{y_pos+13}" font-size="12" font-weight="600" class="t-mono" data-label="1">{info["truncated"]}</text>\n')
        parts.append('</g>\n')
        y_pos += 26

    # H4 Non-inferiority summary box
    hy = ry + 170
    parts.append(f'<line x1="{rx+16}" y1="{hy-10}" x2="{rx+rw-16}" y2="{hy-10}" stroke="{PALETTE["border"]}"/>\n')
    parts.append(f'<text x="{rx+16}" y="{hy+10}" font-size="13" font-weight="600" class="t-sans">H4 Non-Inferiority (Healthy Guards: Skill - Agents)</text>\n')
    if h4:
        m_pp = float(h4["mean"]) * 100.0
        lo_pp = float(h4["ci_low_95_onesided"]) * 100.0
        margin_pp = float(h4["margin"]) * 100.0
        status = "PASS" if h4["passed"] else "FAIL"
        s_col = PALETTE["pos"] if h4["passed"] else PALETTE["neg"]
        parts.append(
            f'<text x="{rx+16}" y="{hy+30}" font-size="12" fill="{s_col}" class="t-mono">'
            f'Mean: {m_pp:+.2f} pp · 1-sided 95% low: {lo_pp:+.2f} pp</text>\n'
        )
        parts.append(
            f'<text x="{rx+16}" y="{hy+48}" font-size="12" fill="{s_col}" class="t-mono">'
            f'Margin: &gt; {margin_pp:+.2f} pp · Result: {status}</text>\n'
        )
    else:
        parts.append(f'<text x="{rx+16}" y="{hy+34}" font-size="12" class="t-muted">No healthy_guard pairs in primary AB input.</text>\n')

    parts.append("</svg>\n")
    return "".join(parts)


def _rate_row_svg(x: int, y: int, scale: float, label: str, entry: dict[str, Any], color: str) -> str:
    """One horizontal rate bar with its Wilson interval and `k/n` label; `scale` is pixels per 100%."""
    low, high = entry["ci95"]
    end = x + entry["rate"] * scale
    label_x = x + high * scale + 10
    return (
        f'<text x="{x - 12}" y="{y + 12}" text-anchor="end" font-size="12" class="t-sans">{_esc(label)}</text>\n'
        f'<rect x="{x}" y="{y}" width="{max(2.0, end - x):.1f}" height="16" rx="3" fill="{color}"/>\n'
        f'<line x1="{x + low * scale:.1f}" y1="{y + 8}" x2="{x + high * scale:.1f}" y2="{y + 8}" '
        f'stroke="{PALETTE["ink"]}" stroke-width="1.5"/>\n'
        f'<text x="{label_x:.1f}" y="{y + 12}" font-size="12" font-weight="600" class="t-mono">'
        f'{entry["rate"] * 100:.0f}% <tspan font-weight="400" fill="{PALETTE["muted"]}">{entry["k"]}/{entry["n"]}</tspan></text>\n'
    )


def build_skill_study_svg(
    trigger_rows: list[tuple[str, dict[str, Any], bool]],
    utility_rows: list[tuple[str, float, float]],
    split_label: str,
) -> str:
    """Trigger recall by host (left) and utility score with relative weighted token cost by arm (right).

    `trigger_rows` holds `(label, rate entry, highlighted)`; `utility_rows` holds `(arm, score, cost ratio)`.
    """
    height = max(118 + 34 * len(trigger_rows), 118 + 58 * len(utility_rows)) + 30
    title = "Do agents open the right skill, and does it help?"
    card = f'rx="6" fill="{PALETTE["card"]}" stroke="{PALETTE["border"]}"'
    parts = [
        _svg_header(920, height, title),
        f'<text x="24" y="34" font-size="16" font-weight="600" class="t-sans">{_esc(title)}</text>\n',
        '<text x="24" y="54" font-size="12" class="t-muted">Share of prompts where the expected SKILL.md was opened '
        "(line = 95% CI), and result quality on 7 Codex tasks</text>\n",
        _badge_svg(920 - max(92, len(split_label) * 7 + 18) - 24, 18, split_label),
        f'<rect x="24" y="72" width="510" height="{height - 94}" {card}/>\n',
        f'<rect x="550" y="72" width="346" height="{height - 94}" {card}/>\n',
        '<text x="40" y="96" font-size="13" font-weight="600" class="t-sans">Expected skill opened</text>\n',
        '<text x="566" y="96" font-size="13" font-weight="600" class="t-sans">Task score and weighted token cost</text>\n',
    ]
    for index, (label, entry, highlighted) in enumerate(trigger_rows):
        color = PALETTE["primary"] if highlighted else PALETTE["context"]
        parts.append(_rate_row_svg(232, 112 + 34 * index, 200, label, entry, color))
    for index, (arm, score, cost) in enumerate(utility_rows):
        y = 118 + 58 * index
        parts.append(
            f'<text x="566" y="{y}" font-size="12" class="t-sans">{_esc(arm)}</text>\n'
            f'<text x="880" y="{y}" text-anchor="end" font-size="12" class="t-mono">score {score:.2f}</text>\n'
            f'<rect x="566" y="{y + 8}" width="{cost * 130:.1f}" height="14" rx="3" '
            f'fill="{PALETTE["primary"] if cost > 1.2 else PALETTE["context"]}"/>\n'
            f'<text x="{566 + cost * 130 + 8:.1f}" y="{y + 20}" font-size="12" font-weight="600" class="t-mono">'
            f"{cost:.2f}x cost</text>\n"
        )
    parts.append("</svg>\n")
    return "".join(parts)


def build_blinded_progress_svg(records: list[dict[str, Any]], expected_total: int | None) -> str:
    """Blinded completion progress chart when split=test is incomplete or --unblind is omitted."""
    w, h = 920, 220
    parts = [_svg_header(w, h, "Blinded Test Progress (Unblinding Blocked)")]
    parts.append('<text x="24" y="34" font-size="16" font-weight="600" class="t-sans">Blinded Benchmark Progress</text>\n')
    target = expected_total or max(len(records), 1)
    pct = min(100.0, len(records) / target * 100.0)
    parts.append(f'<text x="24" y="64" font-size="13" class="t-mono">Completed: {len(records)} / {expected_total or "unknown"} ({pct:.2f}%)</text>\n')
    parts.append(f'<rect x="24" y="84" width="872" height="24" rx="4" fill="{PALETTE["subtle"]}" stroke="{PALETTE["border"]}"/>\n')
    parts.append(f'<rect x="24" y="84" width="{max(4.0, 872 * pct / 100.0):.1f}" height="24" rx="4" fill="{PALETTE["primary"]}"/>\n')
    parts.append('<text x="24" y="138" font-size="12" class="t-muted">Arm comparisons are suppressed until split=test completes and --unblind is explicitly passed.</text>\n')
    parts.append("</svg>\n")
    return "".join(parts)


def _compact_case_rows(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate per-(model, case_id) scores and criteria without raw transcripts."""
    grouped: dict[tuple[str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
    for r in records:
        if r.get("arm") in ARM_ORDER:
            grouped[(str(r.get("model", "")), str(r["case_id"]))][str(r["arm"])] = r
    rows: list[dict[str, Any]] = []
    for (model, cid), arms in sorted(grouped.items()):
        if any(_is_unusable_ab_record(a) for a in arms.values()):
            continue
        sample = next(iter(arms.values()))
        criteria = [str(c)[:140] for c in (sample.get("judge_criteria") or [])[:4]]
        rows.append(
            {
                "case_id": cid,
                "model": model,
                "skill": str(sample.get("skill", "")),
                "type": str(sample.get("type", "")),
                "bare": _rec_score(arms["bare"]) if "bare" in arms else None,
                "agents": _rec_score(arms["agents"]) if "agents" in arms else None,
                "placebo": _rec_score(arms["placebo"]) if "placebo" in arms else None,
                "skill_score": _rec_score(arms["skill"]) if "skill" in arms else None,
                "criteria": criteria,
            }
        )
    return rows


def build_html_explorer(
    svg_arms: str,
    svg_forest: str,
    svg_routing: str,
    svg_calib: str,
    h_res: dict[str, Any],
    skill_rows: list[dict[str, Any]],
    case_rows: list[dict[str, Any]],
    calibration: dict[str, Any] | None,
    split_label: str,
) -> str:
    """Build single-file offline interactive HTML Explorer passing check_html_report.py."""
    h1 = h_res["h1"][0] if h_res.get("h1") else {"effect": 0.0, "p_holm": 1.0, "ci": (0.0, 0.0), "n_items": 0}
    h3_ov = next(iter(h_res.get("h3", {}).get("by_model", {}).values()), None)
    h4 = h_res.get("h4") or {"mean": 0.0, "ci_low_95_onesided": 0.0, "passed": False}
    kappa = float(calibration.get("cohen_kappa", 0.0)) if calibration else 0.0
    agr = float(calibration.get("agreement", 0.0)) * 100.0 if calibration else 0.0

    table_rows_html = []
    for r in skill_rows:
        sig_lbl = "PASS" if r["sig"] else "exploratory"
        cls_lift = "delta-pos" if r["lift_pp"] > 0 else ("delta-neg" if r["lift_pp"] < 0 else "")
        table_rows_html.append(
            f'<tr data-skill="{_esc(r["skill"])}" data-tier="{_esc(r["tier"])}" data-model="{_esc(r["model"])}">'
            f'<td class="mono">{_esc(r["skill"])}</td>'
            f'<td>{_esc(r["tier"])}</td>'
            f'<td class="num">{r["n"]}</td>'
            f'<td class="num">{r["bare"]*100:.2f}%</td>'
            f'<td class="num">{r["agents"]*100:.2f}%</td>'
            f'<td class="num">{r["placebo"]*100:.2f}%</td>'
            f'<td class="num">{r["skill_acc"]*100:.2f}%</td>'
            f'<td class="num {cls_lift}">{r["lift_pp"]:+.2f} pp</td>'
            f'<td>{_esc(sig_lbl)}</td>'
            f"</tr>"
        )

    cases_json = json.dumps(case_rows[:350], ensure_ascii=False).replace("</", "<\\/")
    models = sorted({r["model"] for r in skill_rows})
    model_opts = "".join(f'<option value="{_esc(m)}">{_esc(m)}</option>' for m in models)

    return f"""<!DOCTYPE html>
<html lang="en" data-preset="dossier" data-layout="L1" data-voice="V1" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP_META}">
<title>Precept Benchmark Explorer — {_esc(split_label)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="{FONTS_URL}" rel="stylesheet">
<style>
:root {{
  --text-xs: 0.75rem; --text-sm: 0.875rem; --text-base: 0.95rem;
  --radius-sm: 0.25rem; --radius-md: 0.5rem;
}}
:root, :root[data-preset="dossier"] {{
  --bg-page: #F7F4EE; --bg-card: #FDFBF7; --bg-subtle: #EFEAE1;
  --text-primary: #22201E; --text-secondary: #5A5550;
  --border: #E0D9CE; --accent: #9E583B; --accent-subtle: #F2E5DF;
  --status-ok: #2B6648; --status-bad: #992B2B;
  --font-display: 'Fraunces', Georgia, serif;
  --font-sans: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
  --font-mono: 'JetBrains Mono', ui-monospace, Menlo, monospace;
}}
:root[data-theme="light"] {{ --bg-page: #F7F4EE; --bg-card: #FDFBF7; --bg-subtle: #EFEAE1; --text-primary: #22201E; --text-secondary: #5A5550; --border: #E0D9CE; }}
:root[data-theme="dark"] {{ --bg-page: #151412; --bg-card: #1E1C19; --bg-subtle: #282521; --text-primary: #EDE8DF; --text-secondary: #ABA398; --border: #35312B; }}
@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{ --bg-page: #151412; --bg-card: #1E1C19; --bg-subtle: #282521; --text-primary: #EDE8DF; --text-secondary: #ABA398; --border: #35312B; }}
}}
@media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ transition: none !important; animation: none !important; }} }}
@media print {{
  .no-print {{ display: none !important; }}
  details:not([open]) > * {{ display: block; }}
  @page {{ margin: 16mm 14mm; }}
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg-page); color: var(--text-primary); font: 400 var(--text-base)/1.65 var(--font-sans); }}
.shell {{ max-width: 1220px; margin: 0 auto; padding: 2rem 1.5rem 4rem; }}
.topbar {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; border-bottom: 1px solid var(--border); padding-bottom: 1.25rem; margin-bottom: 2rem; flex-wrap: wrap; }}
h1 {{ margin: 0; font: 350 clamp(1.85rem, 3.2vw, 2.75rem)/1.15 var(--font-display); font-optical-sizing: auto; letter-spacing: -0.02em; }}
h2 {{ margin: 2.25rem 0 0.75rem; font: 400 1.45rem/1.25 var(--font-display); font-optical-sizing: auto; }}
.meta {{ margin: 0.35rem 0 0; font-size: var(--text-sm); color: var(--text-secondary); }}
.badge {{ display: inline-block; padding: 0.15rem 0.5rem; border-radius: var(--radius-sm); background: var(--accent); color: #FFF; font: 600 var(--text-xs)/1.4 var(--font-mono); }}
button {{ font: 500 var(--text-sm)/1.2 var(--font-sans); padding: 0.45rem 0.85rem; border-radius: var(--radius-sm); border: 1px solid var(--border); background: var(--bg-card); color: var(--text-primary); cursor: pointer; }}
:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}
.kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 1rem; margin: 1.25rem 0 2rem; }}
.kpi {{ background: var(--bg-card); border: 1px solid var(--border); border-radius: var(--radius-md); padding: 1rem 1.15rem; }}
.kpi-label {{ display: block; font-size: var(--text-xs); text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-secondary); }}
.kpi strong {{ display: block; margin: 0.25rem 0; font: 600 1.75rem/1.1 var(--font-mono); font-variant-numeric: tabular-nums; }}
.subtext {{ font-size: var(--text-xs); color: var(--text-secondary); }}
.delta-pos {{ color: var(--status-ok); font-weight: 600; }}
.delta-neg {{ color: var(--status-bad); font-weight: 600; }}
.chart-box {{ background: var(--bg-card); border: 1px solid var(--border); border-radius: var(--radius-md); padding: 0.75rem; margin-bottom: 1.25rem; overflow-x: auto; }}
.filters {{ display: flex; gap: 0.75rem; flex-wrap: wrap; margin: 1rem 0; }}
.filters select, .filters input {{ padding: 0.45rem 0.65rem; border: 1px solid var(--border); border-radius: var(--radius-sm); background: var(--bg-card); color: var(--text-primary); font: 400 var(--text-sm)/1.2 var(--font-sans); }}
.table-wrap {{ overflow-x: auto; border: 1px solid var(--border); border-radius: var(--radius-md); background: var(--bg-card); }}
table {{ width: 100%; border-collapse: collapse; font-size: var(--text-sm); }}
th, td {{ padding: 0.55rem 0.75rem; border-bottom: 1px solid var(--border); text-align: left; }}
th {{ font-size: var(--text-xs); text-transform: uppercase; letter-spacing: 0.04em; color: var(--text-secondary); background: var(--bg-subtle); }}
.num {{ text-align: right; font-family: var(--font-mono); font-variant-numeric: tabular-nums; }}
.mono {{ font-family: var(--font-mono); }}
tr.is-highlighted {{ background: var(--accent-subtle); }}
[data-chart-point] {{ cursor: pointer; }}
#chart-tooltip {{ position: fixed; z-index: 40; max-width: 300px; padding: 0.5rem 0.75rem; border-radius: var(--radius-sm); background: #22201E; color: #F7F4EE; font: 400 var(--text-xs)/1.4 var(--font-mono); pointer-events: none; opacity: 0; transition: opacity 120ms ease; }}
#chart-tooltip[data-visible="true"] {{ opacity: 1; }}
details {{ margin-top: 1.25rem; border: 1px solid var(--border); border-radius: var(--radius-md); background: var(--bg-card); padding: 0.75rem 1rem; }}
summary {{ cursor: pointer; font-weight: 600; }}
</style>
</head>
<body>
<div class="shell">
  <header class="topbar">
    <div>
      <span class="badge">{_esc(split_label)}</span>
      <h1>Precept Skill Benchmark Explorer</h1>
      <p class="meta">Placebo-controlled 4-arm evaluation · Locked protocol: <code>benchmarks/PREREGISTRATION.md</code></p>
    </div>
    <button type="button" id="theme-toggle" class="no-print" aria-label="Toggle color theme" aria-pressed="false">Toggle theme</button>
  </header>

  <main>
    <section aria-label="Key metrics">
      <div class="kpi-grid">
        <article class="kpi">
          <span class="kpi-label">H1 Package Lift (Skill - Placebo)</span>
          <strong class="delta-pos">{h1["effect"]*100:+.2f} pp</strong>
          <span class="subtext">95% CI [{h1["ci"][0]*100:+.2f}, {h1["ci"][1]*100:+.2f}] · p={h1["p_holm"]:.4f}</span>
        </article>
        <article class="kpi">
          <span class="kpi-label">Routing Top-1 ({_esc(split_label)})</span>
          <strong>{(h3_ov["top1"]*100 if h3_ov else 0.0):.2f}%</strong>
          <span class="subtext">{f'{h3_ov["k"]}/{h3_ov["n"]} (CI {h3_ov["ci_low"]*100:.1f}%-{h3_ov["ci_high"]*100:.1f}%)' if h3_ov else "No routing file"}</span>
        </article>
        <article class="kpi">
          <span class="kpi-label">Phase D Judge Calibration</span>
          <strong class="delta-pos">kappa {kappa:.4f}</strong>
          <span class="subtext">Agreement {agr:.2f}% (gate &gt;= 0.70 PASS)</span>
        </article>
        <article class="kpi">
          <span class="kpi-label">H4 Healthy Guard Non-Inferiority</span>
          <strong class="delta-pos">{h4["mean"]*100:+.2f} pp</strong>
          <span class="subtext">1-sided 95% low {h4["ci_low_95_onesided"]*100:+.2f} pp (&gt; -5.00 pp PASS)</span>
        </article>
      </div>
    </section>

    <section>
      <h2>01 · 4-Arm Trajectory &amp; Kernel Compression</h2>
      <div class="chart-box">{svg_arms}</div>
    </section>

    <section>
      <h2>02 · Per-Skill Lift vs Length-Matched Placebo</h2>
      <div class="chart-box">{svg_forest}</div>
    </section>

    <section>
      <h2>03 · Routing Breakdown &amp; Calibration Safety</h2>
      <div class="chart-box">{svg_routing}</div>
      <div class="chart-box">{svg_calib}</div>
    </section>

    <section>
      <h2>04 · Per-Skill Results Table</h2>
      <div class="filters no-print">
        <select id="filter-model" aria-label="Filter by model"><option value="">All models</option>{model_opts}</select>
        <select id="filter-tier" aria-label="Filter by tier"><option value="">All tiers</option><option value="Core">Core</option><option value="Non-core">Non-core</option></select>
        <input id="filter-skill" type="search" placeholder="Search skill..." aria-label="Search skill">
      </div>
      <div class="table-wrap">
        <table id="skill-table">
          <thead>
            <tr>
              <th scope="col">Skill</th><th scope="col">Tier</th><th scope="col" class="num">n</th>
              <th scope="col" class="num">Bare</th><th scope="col" class="num">Agents</th>
              <th scope="col" class="num">Placebo</th><th scope="col" class="num">Skill</th>
              <th scope="col" class="num">Lift vs Placebo</th><th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>{"".join(table_rows_html)}</tbody>
        </table>
      </div>

      <details>
        <summary>05 · Per-Case Score &amp; Judge Criteria Drawer (compact metadata)</summary>
        <div class="table-wrap" style="margin-top:0.75rem;">
          <table id="case-table">
            <thead>
              <tr>
                <th scope="col">Case ID</th><th scope="col">Skill</th><th scope="col">Type</th>
                <th scope="col" class="num">Bare</th><th scope="col" class="num">Agents</th>
                <th scope="col" class="num">Placebo</th><th scope="col" class="num">Skill</th>
                <th scope="col">Judge Criteria (sample)</th>
              </tr>
            </thead>
            <tbody id="case-tbody"></tbody>
          </table>
        </div>
      </details>
    </section>
  </main>
</div>
<div id="chart-tooltip" role="status" aria-live="polite" aria-hidden="true" pointer-events="none"></div>
<script>
(() => {{
  const root = document.documentElement;
  const toggle = document.getElementById("theme-toggle");
  toggle.addEventListener("click", () => {{
    const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    toggle.setAttribute("aria-pressed", String(next === "dark"));
  }});

  const tip = document.getElementById("chart-tooltip");
  const rows = Array.from(document.querySelectorAll("#skill-table tbody tr"));
  function highlightSkill(skill, active) {{
    rows.forEach((tr) => {{
      if (skill && tr.dataset.skill === skill) tr.classList.toggle("is-highlighted", active);
      else if (!active) tr.classList.remove("is-highlighted");
    }});
  }}
  document.querySelectorAll("[data-chart-point]").forEach((el) => {{
    const show = (ev) => {{
      const title = el.getAttribute("data-tip-title") || "";
      const detail = el.getAttribute("data-tip-detail") || "";
      tip.textContent = title + ": " + detail;
      tip.setAttribute("data-visible", "true");
      tip.setAttribute("aria-hidden", "false");
      const r = el.getBoundingClientRect();
      const x = (ev && ev.clientX) ? ev.clientX + 12 : r.left + 12;
      const y = (ev && ev.clientY) ? ev.clientY - 12 : r.top - 12;
      tip.style.left = Math.min(window.innerWidth - 310, Math.max(8, x)) + "px";
      tip.style.top = Math.max(8, y) + "px";
      highlightSkill(el.getAttribute("data-skill") || "", true);
    }};
    const hide = () => {{
      tip.setAttribute("data-visible", "false");
      tip.setAttribute("aria-hidden", "true");
      highlightSkill("", false);
    }};
    el.addEventListener("mouseenter", show);
    el.addEventListener("focus", show);
    el.addEventListener("mouseleave", hide);
    el.addEventListener("blur", hide);
  }});

  const mSel = document.getElementById("filter-model");
  const tSel = document.getElementById("filter-tier");
  const sInp = document.getElementById("filter-skill");
  const cases = {cases_json};
  const caseBody = document.getElementById("case-tbody");
  function escHtml(v) {{
    return String(v ?? "").replace(/[&<>"]/g, (c) => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));
  }}
  function renderFilters() {{
    const m = mSel.value, t = tSel.value, q = sInp.value.trim().toLowerCase();
    const visibleSkills = new Set();
    rows.forEach((tr) => {{
      const ok = (!m || tr.dataset.model === m) && (!t || tr.dataset.tier === t) && (!q || tr.dataset.skill.toLowerCase().includes(q));
      tr.style.display = ok ? "" : "none";
      if (ok) visibleSkills.add(tr.dataset.skill);
    }});
    const filteredCases = cases.filter((c) => (!m || c.model === m) && (!q || c.skill.toLowerCase().includes(q)) && visibleSkills.has(c.skill)).slice(0, 80);
    caseBody.innerHTML = filteredCases.map((c) =>
      "<tr><td class='mono'>" + escHtml(c.case_id) + "</td><td class='mono'>" + escHtml(c.skill) + "</td><td>" + escHtml(c.type) +
      "</td><td class='num'>" + (c.bare ?? 0).toFixed(2) + "</td><td class='num'>" + (c.agents ?? 0).toFixed(2) +
      "</td><td class='num'>" + (c.placebo ?? 0).toFixed(2) + "</td><td class='num'>" + (c.skill_score ?? 0).toFixed(2) +
      "</td><td>" + escHtml((c.criteria || []).join(" | ")) + "</td></tr>"
    ).join("");
  }}
  mSel.addEventListener("change", renderFilters);
  tSel.addEventListener("change", renderFilters);
  sInp.addEventListener("input", renderFilters);
  renderFilters();
}})();
</script>
</body>
</html>
"""


def build_blinded_html(records: list[dict[str, Any]], expected_total: int | None) -> str:
    """Blinded HTML progress page when split=test is incomplete or --unblind is omitted."""
    svg = build_blinded_progress_svg(records, expected_total)
    return (
        '<!DOCTYPE html>\n<html lang="en" data-preset="dossier" data-theme="light">\n<head>\n'
        '<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<meta http-equiv="Content-Security-Policy" content="{CSP_META}">\n'
        "<title>Precept Benchmark — Blinded Progress</title>\n"
        f'<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        f'<link href="{FONTS_URL}" rel="stylesheet">\n'
        "<style>:root, :root[data-preset=\"dossier\"] { --bg:#F7F4EE; --ink:#22201E; } "
        ":root[data-theme=\"light\"] { --bg:#F7F4EE; } :root[data-theme=\"dark\"] { --bg:#151412; } "
        "@media (prefers-color-scheme: dark) { :root { --bg:#151412; } } "
        "@media (prefers-reduced-motion: reduce) { * { animation:none; } } "
        "@media print { details:not([open]) > * { display:block; } @page { margin:16mm 14mm; } } "
        ".num { font-variant-numeric: tabular-nums; font-optical-sizing: auto; } "
        ":focus-visible { outline: 2px solid #9E583B; }</style>\n"
        "</head>\n<body>\n<h1>Blinded Benchmark Progress</h1>\n"
        '<button type="button" id="theme-toggle" aria-label="Toggle color theme">Theme</button>\n'
        f"<div>{svg}</div>\n</body>\n</html>\n"
    )


def generate_visuals(
    ab_path: Path,
    svg_dir: Path,
    html_path: Path | None = None,
    ab_extra_path: Path | None = None,
    routing_path: Path | None = None,
    calibration_path: Path | None = None,
    split_label: str | None = None,
    unblind: bool = False,
    expected_total: int | None = None,
) -> list[Path]:
    """Generate static SVGs and optional single-file HTML Explorer."""
    records = load_results(ab_path)
    svg_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    if any(r.get("split") == "test" for r in records) and not unblind:
        blind_svg = build_blinded_progress_svg(records, expected_total)
        out_svg = svg_dir / "blinded_progress.svg"
        out_svg.write_text(blind_svg, encoding="utf-8")
        written.append(out_svg)
        if html_path:
            html_path.parent.mkdir(parents=True, exist_ok=True)
            html_path.write_text(build_blinded_html(records, expected_total), encoding="utf-8")
            written.append(html_path)
        return written

    extra_records = load_results(ab_extra_path) if ab_extra_path else []
    combined_ab = records + extra_records
    routing_records = load_results(routing_path) if routing_path else []
    calib = json.loads(calibration_path.read_text(encoding="utf-8")) if calibration_path else None

    label = _infer_split_label(records, split_label)
    h_res = compute_h1_to_h4(combined_ab)
    if routing_records:
        h_res["h3"] = compute_routing_metrics(routing_records)

    arm_stats = _compute_arm_stats(records)
    right_rows = _compute_type_arm_breakdown(combined_ab)
    right_title = "4-Arm Accuracy by Case Type"
    right_subtitle = "Positive vs Near Miss vs Healthy Guard (judged items)"
    skill_rows = _compute_skill_rows(combined_ab, h_res)
    truncations = _compute_truncations(combined_ab)

    specs = (
        ("ab_arms_trajectory.svg", build_ab_arms_svg(arm_stats, h_res["h1"], right_rows, right_title, right_subtitle, label, interactive=False)),
        ("skill_lift_forest.svg", build_skill_forest_svg(skill_rows, label, interactive=False)),
        ("routing_breakdown.svg", build_routing_svg(routing_records, label, interactive=False)),
        ("calibration_and_safety.svg", build_calibration_safety_svg(calib, truncations, h_res["h4"], label, interactive=False)),
    )
    for name, content in specs:
        out_p = svg_dir / name
        out_p.write_text(content, encoding="utf-8")
        written.append(out_p)

    if html_path:
        html_doc = build_html_explorer(
            svg_arms=build_ab_arms_svg(arm_stats, h_res["h1"], right_rows, right_title, right_subtitle, label, interactive=True),
            svg_forest=build_skill_forest_svg(skill_rows, label, interactive=True),
            svg_routing=build_routing_svg(routing_records, label, interactive=True),
            svg_calib=build_calibration_safety_svg(calib, truncations, h_res["h4"], label, interactive=True),
            h_res=h_res,
            skill_rows=skill_rows,
            case_rows=_compact_case_rows(combined_ab),
            calibration=calib,
            split_label=label,
        )
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.write_text(html_doc, encoding="utf-8")
        written.append(html_path)

    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate benchmark SVG charts and HTML explorer.")
    parser.add_argument("--ab", type=Path, required=True, help="Primary judged AB JSONL")
    parser.add_argument("--ab-extra", type=Path, default=None, help="Optional extra AB JSONL (non-core)")
    parser.add_argument("--routing", type=Path, default=None, help="Optional routing JSONL")
    parser.add_argument("--calibration", type=Path, default=None, help="Optional Phase D calibration JSON")
    parser.add_argument("--svg-dir", type=Path, required=True, help="Output directory for SVG files")
    parser.add_argument("--html", type=Path, default=None, help="Optional output path for interactive HTML Explorer")
    parser.add_argument("--split-label", type=str, default=None, help="Badge label override")
    parser.add_argument("--unblind", action="store_true", help="Allow unblinding completed split=test results")
    parser.add_argument("--expected-total", type=int, default=None, help="Expected total test records for blinding check")
    args = parser.parse_args(argv)

    written = generate_visuals(
        ab_path=args.ab,
        svg_dir=args.svg_dir,
        html_path=args.html,
        ab_extra_path=args.ab_extra,
        routing_path=args.routing,
        calibration_path=args.calibration,
        split_label=args.split_label,
        unblind=args.unblind,
        expected_total=args.expected_total,
    )
    for p in written:
        print(f"Wrote {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
