"""Exploratory paired cost report: arm B versus arm A on the same tasks and run indexes."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from precept_bench.stats import cluster_bootstrap_ci


def load_runs(root: Path) -> list[dict[str, Any]]:
    """Collect one row per run dir that has manifest.json, usage.json, and grade.json."""
    rows = []
    for manifest_path in sorted(root.glob("*/*/r*/manifest.json")):
        run_dir = manifest_path.parent
        if not (run_dir / "usage.json").exists() or not (run_dir / "grade.json").exists():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        usage = json.loads((run_dir / "usage.json").read_text(encoding="utf-8"))
        grade = json.loads((run_dir / "grade.json").read_text(encoding="utf-8"))
        rows.append({
            "label": manifest["label"], "task": manifest["task"], "run": manifest["run"],
            "cost": usage["cost"], "calls": usage["calls"], "solved": bool(grade["solved"]),
        })
    return rows


def _by_key(rows: list[dict[str, Any]], label: str) -> dict[tuple[str, int], dict[str, Any]]:
    return {(row["task"], row["run"]): row for row in rows if row["label"] == label}


def compare(rows: list[dict[str, Any]], base: str, new: str, seed: int = 20261216) -> dict[str, Any]:
    """Geometric-mean cost ratio new/base with a task-clustered bootstrap CI, plus solved and call means."""
    base_rows, new_rows = _by_key(rows, base), _by_key(rows, new)
    keys = sorted(k for k in base_rows if k in new_rows and base_rows[k]["cost"] > 0 and new_rows[k]["cost"] > 0)
    if not keys:
        raise ValueError(f"No paired runs for {base!r} and {new!r}")
    log_ratios = [math.log(new_rows[k]["cost"] / base_rows[k]["cost"]) for k in keys]
    low, high = cluster_bootstrap_ci(log_ratios, [task for task, _ in keys], seed=seed)
    return {
        "exploratory": True,
        "base": base, "new": new, "pairs": len(keys),
        "cost_ratio": math.exp(sum(log_ratios) / len(log_ratios)),
        "cost_ratio_ci95": (math.exp(low), math.exp(high)),
        "solved_base": sum(base_rows[k]["solved"] for k in keys),
        "solved_new": sum(new_rows[k]["solved"] for k in keys),
        "mean_calls_base": sum(base_rows[k]["calls"] for k in keys) / len(keys),
        "mean_calls_new": sum(new_rows[k]["calls"] for k in keys) / len(keys),
    }


def format_report(result: dict[str, Any]) -> str:
    low, high = result["cost_ratio_ci95"]
    return "\n".join([
        f"Exploratory: `{result['new']}` vs `{result['base']}` ({result['pairs']} paired runs)",
        f"- Cost ratio (geometric mean): {result['cost_ratio']:.3f} (95% CI {low:.3f} to {high:.3f})",
        f"- Solved: {result['solved_new']} vs {result['solved_base']}",
        f"- Mean calls: {result['mean_calls_new']:.1f} vs {result['mean_calls_base']:.1f}",
    ])
