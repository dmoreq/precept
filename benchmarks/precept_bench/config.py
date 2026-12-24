"""Configuration, paths, clusters, token caps, and model pricing for precept-bench."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

BENCH_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BENCH_DIR.parent
SKILLS_DIR = REPO_ROOT / "skills"
AGENTS_MD = REPO_ROOT / "rules" / "AGENTS.md"
CASES_DIR = BENCH_DIR / "cases"
LOCK_FILE = CASES_DIR / "LOCK.json"
MODELS_YAML = BENCH_DIR / "models.yaml"
PLACEBO_MAP_YAML = BENCH_DIR / "placebo_map.yaml"

OUT_DIR = REPO_ROOT / ".tmp" / "benchmarks"
LEDGER_PATH = OUT_DIR / "ledger.sqlite"
SPEND_LOG_PATH = OUT_DIR / "spend_log.jsonl"
WORK_DIR = OUT_DIR / "work"
RUNS_DIR = OUT_DIR / "runs"

MAX_OUTPUT_TOKENS: dict[str, int] = {
    "routing": 200,
    "tool_trace": 300,
    "ab": 2000,
    "judge": 600,
}

BUDGET_FRACTION = 0.7
MONTHLY_RESERVE_USD = 5.0

GATE_ROUTING_TOP1 = 0.90
GATE_MIN_LIFT_PP = 10.0
GATE_NONINFERIORITY_MARGIN = -0.05

# Skills that locked prereg-v1 cases name but this repo does not ship: engram-first moved to the engram repo,
# release-workflow never existed here. Their cases stay on disk unchanged and are skipped at load time.
EXTERNAL_SKILLS: tuple[str, ...] = ("engram-first", "release-workflow")

CORE_SKILLS: tuple[str, ...] = (
    "code-review",
    "algorithm-optimization",
    "codebase-minimalism",
    "doubt-driven-development",
    "code-minimalism",
    "python-pro",
    "tech-research",
    "technical-reporting",
    "python-testing",
)

SKILL_CLUSTERS: dict[str, tuple[str, ...]] = {
    "python-core": (
        "python-pro",
        "python-testing",
        "python-performance",
        "polars-duckdb",
    ),
    "review-refactor": (
        "code-review",
        "code-minimalism",
        "codebase-minimalism",
        "codebase-contracts",
        "deprecation-migration",
        "precommit-initialization",
    ),
    "process": (
        "debugging-and-error-recovery",
        "doubt-driven-development",
        "spec-driven-design",
        "tech-research",
        "algorithm-optimization",
    ),
    "data": (
        "data-science",
        "data-visualization",
        "plotly-dash",
        "technical-reporting",
        "html-report",
    ),
    "ui": (
        "dashboard-design",
        "design-system",
        "ui-accessibility",
        "ux-critic",
        "ux-product-shaper",
    ),
    "polyglot": (
        "rust-pro",
        "flutter-pro",
    ),
}


@dataclass(frozen=True)
class ModelSpec:
    """Resolved model configuration and per-million-token pricing."""

    alias: str
    slug: str
    input_per_1m: float
    output_per_1m: float


def load_models_config(path: Path = MODELS_YAML) -> dict[str, ModelSpec]:
    """Load model aliases and pricing from models.yaml."""
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    models_raw = raw.get("models", {})
    return {
        alias: ModelSpec(
            alias=alias,
            slug=str(entry["slug"]),
            input_per_1m=float(entry.get("input_per_1m", 0.0)),
            output_per_1m=float(entry.get("output_per_1m", 0.0)),
        )
        for alias, entry in models_raw.items()
    }
