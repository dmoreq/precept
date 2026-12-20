"""In-memory single-variable kernel ablations for the agentic cost benchmark."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

KERNEL_BYTE_CAP = 14_336  # 14.0 KiB ceiling for rules/AGENTS.md with ablations applied.


@dataclass(frozen=True, slots=True)
class AblationSpec:
    """One reproducible edit patch applied to `rules/AGENTS.md` in memory."""

    name: str
    edits: tuple[tuple[str, str], ...]
    target_metric: str
    expected_direction: str
    description: str


ABLATIONS: dict[str, AblationSpec] = {
    "term-lag": AblationSpec(
        name="term-lag",
        edits=(
            (
                "- **Verify-and-Stop Invariant**: Stop immediately once acceptance criteria and verification pass; no unrequested cleanup. Before the final reply, check each requirement against the diff (no extra call).",
                "- **Verify-and-Stop Invariant**: Stop immediately once acceptance criteria and verification pass; no unrequested cleanup. After targeted tests pass, run no extra exploratory searches or out-of-scope cleanup edits. Before the final reply, check each requirement against the diff (no extra call).",
            ),
        ),
        target_metric="post_last_edit_calls",
        expected_direction="down",
        description="Suppress exploratory searches and cleanup after targeted tests pass.",
    ),
    "minimal-only": AblationSpec(
        name="minimal-only",
        edits=(
            (
                "(5) *Minimal Working Diff*: no single-implementation interfaces, single-product factories, or speculative configs.",
                "(5) *Minimal Working Diff*: prefer editing/deleting existing code over new helpers; no single-implementation interfaces, single-product factories, or speculative configs.",
            ),
        ),
        target_metric="loc_added",
        expected_direction="down",
        description="Prefer editing/deleting existing code over adding new helpers.",
    ),
    "hybrid-read-scoped": AblationSpec(
        name="hybrid-read-scoped",
        edits=(
            (
                "Follow **`engram-first`** and query `eg` (prefer MCP `engram`, else CLI `eg`) before full-file reads or broad greps.",
                "Follow **`engram-first`** and query `eg` (prefer MCP `engram`, else CLI `eg`) before full-file reads or broad greps; for 1–2 known short files (<= 800 lines) with no caller/reuse lookup needed, read directly.",
            ),
        ),
        target_metric="calls",
        expected_direction="down",
        description="Bypass eg for 1-2 short known files when no caller/reuse lookup is needed.",
    ),
}


def canonical_ablations(names: Iterable[str]) -> tuple[str, ...]:
    """Validate, deduplicate, and sort ablation names for deterministic labels."""
    unique = {name.strip() for name in names if name.strip()}
    unknown = sorted(unique - set(ABLATIONS))
    if unknown:
        raise ValueError(f"Unknown ablation(s): {', '.join(unknown)}")
    return tuple(sorted(unique))


def apply_ablations(kernel_text: str, names: Iterable[str]) -> str:
    """Apply validated ablations in canonical order; fail loudly if any anchor is not unique."""
    text = kernel_text
    for name in canonical_ablations(names):
        for anchor, replacement in ABLATIONS[name].edits:
            count = text.count(anchor)
            if count != 1:
                raise ValueError(
                    f"Ablation {name!r} anchor matched {count} times (expected 1): {anchor[:80]!r}"
                )
            text = text.replace(anchor, replacement, 1)
    return text


def parse_spec(spec: str) -> tuple[str, str | None, tuple[str, ...]]:
    """Parse specs such as `bare`, `agents`, `agents@v5.0.0`, `agents@HEAD+term-lag`."""
    raw = spec.strip()
    if not raw:
        raise ValueError("Empty arm spec")
    parts = [part.strip() for part in raw.split("+")]
    head, ablation_parts = parts[0], parts[1:]
    if "@" in head:
        arm, ref = head.split("@", 1)
        kernel_ref: str | None = ref.strip() or None
    else:
        arm, kernel_ref = head, None
    arm = arm.strip()
    if arm not in ("bare", "agents"):
        raise ValueError(f"Unknown arm in spec {spec!r}: {arm!r}")
    ablations = canonical_ablations(ablation_parts)
    if arm == "bare" and ablations:
        raise ValueError(f"Ablations are not allowed on bare arm: {spec!r}")
    if arm == "bare" and kernel_ref is not None:
        raise ValueError(f"kernel_ref is not allowed on bare arm: {spec!r}")
    return arm, kernel_ref, ablations
