"""Tests for skills schema validation, frontmatter integrity, and progressive disclosure budgets."""
import re
from pathlib import Path

import yaml

REPO_DIR = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_DIR / "skills"


def get_all_skills():
    """Retrieve all directories in skills/."""
    return sorted([d for d in SKILLS_DIR.iterdir() if d.is_dir()])


def parse_frontmatter(file_path: Path):
    """Parse YAML frontmatter from a markdown file."""
    content = file_path.read_text(encoding="utf-8")
    # Codex skips a skill unless both fences are lines of their own.
    match = re.match(r"---\n(.*?\n)---\n(.*)", content, re.DOTALL)
    if match is None:
        return None, content
    frontmatter_raw, body = match.groups()
    data = yaml.safe_load(frontmatter_raw)
    return data, body


def test_every_skill_has_skill_md():
    """Verify that every subdirectory in skills/ has a SKILL.md file."""
    skills = get_all_skills()
    assert skills, "No skill directories found under skills/"
    for skill_dir in skills:
        skill_file = skill_dir / "SKILL.md"
        assert skill_file.exists(), f"Missing SKILL.md in {skill_dir.name}"


def test_skills_frontmatter_and_progressive_disclosure():
    """Verify YAML frontmatter schema and progressive disclosure line/byte budgets."""
    for skill_dir in get_all_skills():
        skill_file = skill_dir / "SKILL.md"
        content = skill_file.read_text(encoding="utf-8")
        lines = content.splitlines()
        assert len(lines) <= 250, (
            f"{skill_file.name} in {skill_dir.name} has {len(lines)} lines (>250); "
            "offload details to references/ for progressive disclosure."
        )
        assert len(content.encode("utf-8")) <= 12000, (
            f"{skill_file.name} in {skill_dir.name} exceeds 12 KB progressive disclosure budget."
        )

        fm, body = parse_frontmatter(skill_file)
        assert fm is not None, f"Failed to parse YAML frontmatter in {skill_file}"
        for required_key in ("name", "description", "risk", "source", "date_added"):
            assert required_key in fm, f"Missing '{required_key}' in frontmatter of {skill_file}"
        assert fm["name"] == skill_dir.name, (
            f"Skill name '{fm['name']}' does not match directory '{skill_dir.name}'"
        )
        desc = fm["description"].strip()
        assert len(desc) > 20, f"Description too short in {skill_file}"
        assert len(desc) <= 500, f"Description too verbose (>500 chars) in {skill_file}"


def test_rules_agents_md_under_truncation_cap():
    """Verify rules/AGENTS.md stays comfortably below host truncation limits (<= 18 KB)."""
    rules_file = REPO_DIR / "rules" / "AGENTS.md"
    size = rules_file.stat().st_size
    assert size <= 18000, f"rules/AGENTS.md is {size} bytes (>18,000); risk of host prompt truncation."
