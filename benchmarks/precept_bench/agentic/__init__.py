"""Agentic cost benchmark: multi-call agent runs on fixture apps, graded by hidden tests.

Separate from the single-turn `prereg-v1` suite. See benchmarks/AGENTIC.md.
"""

from __future__ import annotations

from pathlib import Path

from precept_bench.config import OUT_DIR

AGENTIC_DIR: Path = OUT_DIR / "agentic"
FIXTURE_DIR: Path = AGENTIC_DIR / "fixtures"
RUNS_DIR: Path = AGENTIC_DIR / "runs"
