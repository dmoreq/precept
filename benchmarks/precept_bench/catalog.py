"""Skill catalog loader and cross-cluster length-matched placebo mapper."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

import yaml

from precept_bench.config import PLACEBO_MAP_YAML, SKILL_CLUSTERS, SKILLS_DIR


def _extract_frontmatter(text: str) -> dict[str, str]:
    """Parse YAML frontmatter block between leading '---' fences."""
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    data = yaml.safe_load(parts[1]) or {}
    return {
        "name": str(data.get("name", "")).strip(),
        "description": str(data.get("description", "")).strip(),
    }


def load_catalog(skills_dir: Path = SKILLS_DIR) -> list[dict[str, str]]:
    """Return sorted list of {name, description} for all skills in skills_dir."""
    entries: list[dict[str, str]] = []
    for skill_dir in sorted(d for d in skills_dir.iterdir() if d.is_dir()):
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            continue
        meta = _extract_frontmatter(skill_md.read_text(encoding="utf-8"))
        entries.append(
            {
                "name": meta.get("name") or skill_dir.name,
                "description": meta.get("description", ""),
            }
        )
    return entries


def load_skill_body(skill_name: str, skills_dir: Path = SKILLS_DIR) -> str:
    """Return full SKILL.md text for a given skill name."""
    path = skills_dir / skill_name / "SKILL.md"
    if not path.is_file():
        raise FileNotFoundError(f"Skill file not found: {path}")
    return path.read_text(encoding="utf-8")


def skill_to_cluster_map() -> dict[str, str]:
    """Invert SKILL_CLUSTERS into {skill_name: cluster_name}."""
    mapping: dict[str, str] = {}
    for cluster, members in SKILL_CLUSTERS.items():
        for m in members:
            mapping[m] = cluster
    return mapping


def _undirected_mention_graph(bodies: dict[str, str]) -> dict[str, set[str]]:
    """Build undirected adjacency map where skill A's SKILL.md explicitly mentions skill B."""
    names = sorted(bodies)
    graph: dict[str, set[str]] = {n: set() for n in names}
    patterns = {n: re.compile(rf"(?<![A-Za-z0-9_-]){re.escape(n)}(?![A-Za-z0-9_-])") for n in names}
    for src, text in bodies.items():
        for dst, pat in patterns.items():
            if dst != src and pat.search(text):
                graph[src].add(dst)
                graph[dst].add(src)
    return graph


def generate_placebo_map(
    skills_dir: Path = SKILLS_DIR,
    out_path: Path | None = PLACEBO_MAP_YAML,
) -> dict[str, dict[str, Any]]:
    """Map each skill to the closest-length, graph-orthogonal skill from a different cluster."""
    clusters = skill_to_cluster_map()
    bodies = {
        item["name"]: load_skill_body(item["name"], skills_dir=skills_dir)
        for item in load_catalog(skills_dir=skills_dir)
    }
    lengths = {name: len(txt) for name, txt in bodies.items()}
    mentions = _undirected_mention_graph(bodies)

    result: dict[str, dict[str, Any]] = {}
    for skill in sorted(lengths):
        my_cluster = clusters.get(skill)
        my_len = lengths[skill]
        candidates = [
            other
            for other in sorted(lengths)
            if other != skill
            and clusters.get(other) != my_cluster
            and other not in mentions[skill]
            and not (skill == "html-report" and clusters.get(other) == "ui")
            and not (my_cluster == "ui" and other == "html-report")
        ]
        if not candidates:
            raise ValueError(f"No graph-orthogonal cross-cluster placebo candidate for {skill}")
        best = min(candidates, key=lambda o: (abs(lengths[o] - my_len), o))
        rel_diff = abs(lengths[best] - my_len) / max(1, my_len)
        entry: dict[str, Any] = {
            "placebo": best,
            "skill_cluster": my_cluster,
            "placebo_cluster": clusters.get(best),
            "skill_chars": my_len,
            "placebo_chars": lengths[best],
            "rel_len_diff": round(rel_diff, 4),
        }
        if rel_diff > 0.25:
            entry["warning"] = f"length diff {rel_diff:.1%} exceeds 25%"
        result[skill] = entry

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(yaml.safe_dump({"placebo_map": result}, sort_keys=False), encoding="utf-8")
    return result


def load_placebo_map(path: Path = PLACEBO_MAP_YAML) -> dict[str, dict[str, Any]]:
    """Load placebo_map.yaml or generate it if absent."""
    if not path.is_file():
        return generate_placebo_map(out_path=path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return dict(raw.get("placebo_map", {}))
