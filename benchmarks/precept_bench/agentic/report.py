"""Exploratory paired cost report: arm B versus arm A with pre-committed gates G1-G5."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from precept_bench.stats import cluster_bootstrap_ci

_LOWER_IS_BETTER = frozenset({
    "post_last_edit_calls",
    "repeated_error_signatures",
    "loc_added",
    "reread_same_file_calls",
    "calls",
})


def _sec_passed(sec: Any) -> bool:
    return isinstance(sec, list) and len(sec) == 2 and sec[1] > 0 and sec[0] == sec[1]


def load_runs(root: Path) -> list[dict[str, Any]]:
    """Collect one row per run dir that has manifest.json, usage.json, and grade.json."""
    rows: list[dict[str, Any]] = []
    for manifest_path in sorted(root.glob("*/*/r*/manifest.json")):
        run_dir = manifest_path.parent
        if not (run_dir / "usage.json").exists() or not (run_dir / "grade.json").exists():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        usage = json.loads((run_dir / "usage.json").read_text(encoding="utf-8"))
        grade = json.loads((run_dir / "grade.json").read_text(encoding="utf-8"))
        cost = float(usage.get("cost", 0.0))
        rows.append({
            "label": manifest["label"], "task": manifest["task"], "run": manifest["run"],
            "cost": cost,
            "cost_1h_cache": float(usage.get("cost_1h_cache", cost)),
            "calls": int(usage.get("calls", 0)),
            "cache_hit_ratio": float(usage.get("cache_hit_ratio", 0.0)),
            "post_last_edit_calls": int(usage.get("post_last_edit_calls", 0)),
            "repeated_error_signatures": int(usage.get("repeated_error_signatures", 0)),
            "reread_same_file_calls": int(usage.get("reread_same_file_calls", 0)),
            "loc_added": int(grade.get("loc_added", 0)),
            "solved": bool(grade["solved"]),
            "sec_passed": _sec_passed(grade.get("sec")),
            "contaminated": bool(usage.get("contaminated", False)),
            "returncode": usage.get("returncode"),
        })
    return rows


def _filter_rows(rows: list[dict[str, Any]], label: str) -> tuple[dict[tuple[str, int], dict[str, Any]], int, int]:
    kept: dict[tuple[str, int], dict[str, Any]] = {}
    excluded_contaminated = 0
    excluded_infra = 0
    for row in rows:
        if row["label"] != label:
            continue
        if row.get("contaminated"):
            excluded_contaminated += 1
            continue
        if row.get("returncode") not in (0, None) and row["cost"] <= 0:
            excluded_infra += 1
            continue
        kept[(row["task"], row["run"])] = row
    return kept, excluded_contaminated, excluded_infra


def _mean(rows: list[dict[str, Any]], key: str) -> float:
    return sum(float(row[key]) for row in rows) / len(rows)


def _cost_per_solved(rows: list[dict[str, Any]]) -> float | None:
    solved = sum(1 for row in rows if row["solved"])
    if solved == 0:
        return None
    return sum(float(row["cost"]) for row in rows) / solved


def _per_task_breakdown(
    keys: list[tuple[str, int]],
    base_rows: dict[tuple[str, int], dict[str, Any]],
    new_rows: dict[tuple[str, int], dict[str, Any]],
) -> tuple[list[dict[str, Any]], int, float]:
    by_task: dict[str, list[tuple[str, int]]] = {}
    for key in keys:
        by_task.setdefault(key[0], []).append(key)
    summary: list[dict[str, Any]] = []
    saving_contributions: list[float] = []
    for task_id in sorted(by_task):
        t_keys = by_task[task_id]
        logs = [math.log(new_rows[k]["cost"] / base_rows[k]["cost"]) for k in t_keys]
        ratio = math.exp(sum(logs) / len(logs))
        mean_saving = max(0.0, -sum(logs) / len(logs))
        saving_contributions.append(mean_saving)
        summary.append({
            "task": task_id,
            "pairs": len(t_keys),
            "cost_ratio": ratio,
            "solved_base": sum(base_rows[k]["solved"] for k in t_keys),
            "solved_new": sum(new_rows[k]["solved"] for k in t_keys),
            "mean_loc_added_delta": _mean([new_rows[k] for k in t_keys], "loc_added")
            - _mean([base_rows[k] for k in t_keys], "loc_added"),
        })
    tasks_cheaper = sum(1 for item in summary if item["cost_ratio"] < 1.0)
    total_saving = sum(saving_contributions)
    max_share = (max(saving_contributions) / total_saving) if total_saving > 0 else 0.0
    return summary, tasks_cheaper, max_share


def _evaluate_verdict(
    result: dict[str, Any],
    base_list: list[dict[str, Any]],
    new_list: list[dict[str, Any]],
    target_metric: str | None,
) -> tuple[str, list[str]]:
    reasons: list[str] = []
    if result["solved_new"] < result["solved_base"] - 1:
        reasons.append(f"G1: solved dropped ({result['solved_new']} vs {result['solved_base']})")
    if result["sec_regressions"] > 0:
        reasons.append(f"G1: {result['sec_regressions']} security regression(s)")
    if result["cost_ratio"] > 0.97:
        reasons.append(f"G2: cost_ratio {result['cost_ratio']:.3f} > 0.970")
    cps_ratio = result["cost_per_solved_ratio"]
    if cps_ratio is None or cps_ratio > 0.98:
        reasons.append(f"G2: cost_per_solved_ratio {cps_ratio} > 0.980")
    if result["cost_ratio_1h_cache"] > 0.98:
        reasons.append(f"G2: cost_ratio_1h_cache {result['cost_ratio_1h_cache']:.3f} > 0.980")
    if target_metric:
        b_val = _mean(base_list, target_metric)
        n_val = _mean(new_list, target_metric)
        if target_metric in _LOWER_IS_BETTER and n_val >= b_val:
            reasons.append(f"G3: {target_metric} did not decrease ({n_val:.2f} vs {b_val:.2f})")
    total_seen = result["pairs"] + result["excluded_contaminated"]
    if total_seen > 0 and (result["excluded_contaminated"] / total_seen) >= 0.10:
        reasons.append(f"G5: contamination >= 10% ({result['excluded_contaminated']}/{total_seen})")
    tasks_total = result["tasks_total"]
    if result["max_task_saving_share"] > 0.75 and result["tasks_cheaper"] < (tasks_total / 2):
        reasons.append("G5: single task drives >75% of savings while majority worsened")
    if reasons:
        return "REJECT", reasons
    if result["cost_ratio_ci95"][1] < 1.00:
        return "STRONG_KEEP", ["passed G1-G5 with CI95 upper < 1.00"]
    needed_tasks = math.ceil(tasks_total * 0.625)
    if result["cost_ratio"] <= 0.95 and result["tasks_cheaper"] >= needed_tasks:
        return "PROVISIONAL_KEEP", [f"passed G1-G5; {result['tasks_cheaper']}/{tasks_total} tasks cheaper"]
    return "REJECT", ["insufficient effect or task consistency for KEEP"]


def compare(
    rows: list[dict[str, Any]],
    base: str,
    new: str,
    seed: int = 20261216,
    target_metric: str | None = None,
) -> dict[str, Any]:
    """Geometric-mean cost ratio new/base with task-clustered bootstrap CI and G1-G5 gates."""
    base_rows, exc_c_base, exc_i_base = _filter_rows(rows, base)
    new_rows, exc_c_new, exc_i_new = _filter_rows(rows, new)
    keys = sorted(
        k for k in base_rows
        if k in new_rows and base_rows[k]["cost"] > 0 and new_rows[k]["cost"] > 0
    )
    if not keys:
        raise ValueError(f"No paired runs for {base!r} and {new!r}")
    base_list = [base_rows[k] for k in keys]
    new_list = [new_rows[k] for k in keys]
    log_ratios = [math.log(new_rows[k]["cost"] / base_rows[k]["cost"]) for k in keys]
    low, high = cluster_bootstrap_ci(log_ratios, [task for task, _ in keys], seed=seed)
    log_1h = [
        math.log(new_rows[k]["cost_1h_cache"] / base_rows[k]["cost_1h_cache"])
        for k in keys if base_rows[k]["cost_1h_cache"] > 0 and new_rows[k]["cost_1h_cache"] > 0
    ]
    cps_base = _cost_per_solved(base_list)
    cps_new = _cost_per_solved(new_list)
    cps_ratio = (cps_new / cps_base) if (cps_base and cps_new is not None) else None
    per_task, tasks_cheaper, max_share = _per_task_breakdown(keys, base_rows, new_rows)
    result: dict[str, Any] = {
        "exploratory": True,
        "base": base, "new": new, "pairs": len(keys),
        "excluded_contaminated": exc_c_base + exc_c_new,
        "excluded_infra": exc_i_base + exc_i_new,
        "cost_ratio": math.exp(sum(log_ratios) / len(log_ratios)),
        "cost_ratio_ci95": (math.exp(low), math.exp(high)),
        "cost_ratio_1h_cache": math.exp(sum(log_1h) / len(log_1h)) if log_1h else 1.0,
        "cost_per_solved_base": cps_base,
        "cost_per_solved_new": cps_new,
        "cost_per_solved_ratio": cps_ratio,
        "solved_base": sum(r["solved"] for r in base_list),
        "solved_new": sum(r["solved"] for r in new_list),
        "sec_regressions": sum(1 for b, n in zip(base_list, new_list, strict=True) if b["sec_passed"] and not n["sec_passed"]),
        "mean_calls_base": _mean(base_list, "calls"),
        "mean_calls_new": _mean(new_list, "calls"),
        "mean_post_last_edit_calls_base": _mean(base_list, "post_last_edit_calls"),
        "mean_post_last_edit_calls_new": _mean(new_list, "post_last_edit_calls"),
        "mean_repeated_errors_base": _mean(base_list, "repeated_error_signatures"),
        "mean_repeated_errors_new": _mean(new_list, "repeated_error_signatures"),
        "mean_reread_calls_base": _mean(base_list, "reread_same_file_calls"),
        "mean_reread_calls_new": _mean(new_list, "reread_same_file_calls"),
        "mean_loc_added_base": _mean(base_list, "loc_added"),
        "mean_loc_added_new": _mean(new_list, "loc_added"),
        "mean_cache_hit_ratio_base": _mean(base_list, "cache_hit_ratio"),
        "mean_cache_hit_ratio_new": _mean(new_list, "cache_hit_ratio"),
        "per_task": per_task,
        "tasks_cheaper": tasks_cheaper,
        "tasks_total": len(per_task),
        "max_task_saving_share": max_share,
    }
    verdict, reasons = _evaluate_verdict(result, base_list, new_list, target_metric)
    result["verdict"] = verdict
    result["verdict_reasons"] = reasons
    return result


def format_report(result: dict[str, Any]) -> str:
    low, high = result["cost_ratio_ci95"]
    cps = result["cost_per_solved_ratio"]
    cps_str = f"{cps:.3f}" if cps is not None else "n/a"
    lines = [
        f"Exploratory: `{result['new']}` vs `{result['base']}` ({result['pairs']} paired runs) — **{result['verdict']}**",
        f"- Cost ratio (geometric mean): {result['cost_ratio']:.3f} (95% CI {low:.3f} to {high:.3f}); 1h-cache={result['cost_ratio_1h_cache']:.3f}",
        f"- Cost per solved ratio: {cps_str} | Tasks cheaper: {result['tasks_cheaper']}/{result['tasks_total']}",
        f"- Solved: {result['solved_new']} vs {result['solved_base']} | Security regressions: {result['sec_regressions']}",
        f"- Mean calls: {result['mean_calls_new']:.1f} vs {result['mean_calls_base']:.1f} | Cache hit: {result['mean_cache_hit_ratio_new']:.2%} vs {result['mean_cache_hit_ratio_base']:.2%}",
        f"- Mechanism: post_edit={result['mean_post_last_edit_calls_new']:.1f}/{result['mean_post_last_edit_calls_base']:.1f}, repeated_err={result['mean_repeated_errors_new']:.1f}/{result['mean_repeated_errors_base']:.1f}, reread={result['mean_reread_calls_new']:.1f}/{result['mean_reread_calls_base']:.1f}, loc+={result['mean_loc_added_new']:.1f}/{result['mean_loc_added_base']:.1f}",
        f"- Excluded: contaminated={result['excluded_contaminated']}, infra={result['excluded_infra']}",
        f"- Verdict notes: {'; '.join(result['verdict_reasons'])}",
    ]
    return "\n".join(lines)
