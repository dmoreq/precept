"""Prompt builders for bare, agents, placebo, skill, and routing evaluation arms."""

from __future__ import annotations

import hashlib
import random
from pathlib import Path
from typing import Any

from precept_bench.catalog import load_catalog, load_placebo_map, load_skill_body
from precept_bench.config import AGENTS_MD, PLACEBO_MAP_YAML, SKILLS_DIR

BARE_SYSTEM_PROMPT = "You are a helpful coding assistant."


def shuffle_catalog_for_case(catalog: list[dict[str, str]], case_id: str) -> list[dict[str, str]]:
    """Deterministically shuffle catalog order per case_id to eliminate position bias."""
    items = list(catalog)
    seed_int = int(hashlib.sha256(case_id.encode("utf-8")).hexdigest()[:16], 16)
    random.Random(seed_int).shuffle(items)
    return items


def build_system_prompt(
    arm: str,
    skill_name: str | None = None,
    catalog: list[dict[str, str]] | None = None,
    case_id: str | None = None,
    agents_md_path: Path = AGENTS_MD,
    skills_dir: Path = SKILLS_DIR,
    placebo_map_path: Path = PLACEBO_MAP_YAML,
) -> str:
    """Build system prompt for arm: bare | agents | placebo | skill | routing."""
    if arm == "bare":
        return BARE_SYSTEM_PROMPT

    agents_text = agents_md_path.read_text(encoding="utf-8")
    if arm == "agents":
        return agents_text

    if arm == "placebo":
        if not skill_name:
            raise ValueError("skill_name is required for arm='placebo'")
        pmap = load_placebo_map(placebo_map_path)
        if skill_name not in pmap:
            raise KeyError(f"Skill '{skill_name}' missing from placebo map")
        placebo_skill = str(pmap[skill_name]["placebo"])
        skill_text = load_skill_body(placebo_skill, skills_dir=skills_dir)
        return f"{agents_text}\n\n# Active skill\n{skill_text}"

    if arm == "skill":
        if not skill_name:
            raise ValueError("skill_name is required for arm='skill'")
        skill_text = load_skill_body(skill_name, skills_dir=skills_dir)
        return f"{agents_text}\n\n# Active skill\n{skill_text}"

    if arm == "routing":
        items = list(catalog if catalog is not None else load_catalog(skills_dir=skills_dir))
        if case_id:
            items = shuffle_catalog_for_case(items, case_id)
        catalog_lines = "\n".join(f"- {item['name']}: {item['description']}" for item in items)
        return (
            f"{agents_text}\n\n"
            "# Available Skills Catalog\n"
            f"{catalog_lines}\n\n"
            "# Routing Task\n"
            "Select the single best skill from the catalog for the user request, "
            'or "none" if no skill applies. '
            'Respond ONLY with a JSON object: {"skill": "<name>|none"}.'
        )

    raise ValueError(f"Unknown arm: {arm}")


def build_user_prompt(case: dict[str, Any]) -> str:
    """Assemble the user prompt, appending fixtures or tool-trace context when present."""
    parts = [str(case["prompt"]).strip()]
    fixtures = case.get("fixtures")
    if fixtures:
        if isinstance(fixtures, dict):
            for fname, content in fixtures.items():
                parts.append(f"\n### Fixture: `{fname}`\n```\n{str(content).strip()}\n```")
        else:
            parts.append(f"\n### Context\n{str(fixtures).strip()}")
    if case.get("kind") == "tool_trace":
        parts.append(
            "\nRespond ONLY with a single JSON object representing your next tool call: "
            '{"tool": "<tool_name>", "args": {<arguments>}}.'
        )
    return "\n".join(parts)
