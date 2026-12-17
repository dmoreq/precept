"""Lexical and jargon leakage detector between benchmark cases and SKILL.md."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any

from precept_bench.cases import discover_suite_files, load_cases
from precept_bench.catalog import load_skill_body
from precept_bench.config import AGENTS_MD, SKILLS_DIR

HARDCODED_JARGON: tuple[str, ...] = (
    "ponytail",
    "Goldfish",
    "Peanuts",
    "Hay",
    "Kanso",
    "Ma",
    "Shibumi",
    "Zero-Decision",
    "FeatureRange",
)

_TOKEN_RE = re.compile(r"(?:\*\*([^*]{3,40})\*\*|`([^`]{3,40})`)")
_WORD_RE = re.compile(r"[a-z0-9_]{2,}")
_INTERNAL_REF_RE = re.compile(r"^(?:references/|scripts/|rules/|\.engram/|eg\s)")


def _words(text: str) -> list[str]:
    return _WORD_RE.findall(text.lower())


def _shingles(words: list[str], k: int = 8) -> set[tuple[str, ...]]:
    if len(words) < k:
        return set()
    return {tuple(words[i : i + k]) for i in range(len(words) - k + 1)}


def extract_skill_jargon(
    skill_text: str,
    agents_text: str,
    extra_jargon: tuple[str, ...] = HARDCODED_JARGON,
) -> set[str]:
    """Extract precept-specific jargon: hardcoded markers + internal precept file/CLI refs not in AGENTS.md."""
    agents_lower = agents_text.lower()
    terms: set[str] = set(extra_jargon)
    for m in _TOKEN_RE.finditer(skill_text):
        tok = (m.group(1) or m.group(2) or "").strip("`.,:;()[] ")
        if len(tok) >= 4 and tok.lower() not in agents_lower and _INTERNAL_REF_RE.match(tok):
            terms.add(tok)
    return terms


def check_case_leakage(
    case: dict[str, Any],
    skill_text: str,
    agents_text: str,
    shingle_size: int = 8,
) -> dict[str, Any]:
    """Check one case (prompt + judge_criteria) against SKILL.md for n-gram or jargon leakage."""
    case_parts = [str(case.get("prompt", ""))]
    case_parts.extend(str(c) for c in (case.get("judge_criteria") or []))
    case_text = "\n".join(case_parts)

    skill_shingles = _shingles(_words(skill_text), k=shingle_size)
    case_shingles = _shingles(_words(case_text), k=shingle_size)
    overlap = skill_shingles & case_shingles

    jargon_terms = extract_skill_jargon(skill_text, agents_text)
    found_jargon = sorted(
        t for t in jargon_terms if re.search(rf"(?<!\w){re.escape(t)}(?!\w)", case_text, re.IGNORECASE)
    )
    flagged = bool(overlap or found_jargon)
    return {
        "case_id": case["case_id"],
        "skill": case["skill"],
        "flagged": flagged,
        "shingle_matches": len(overlap),
        "jargon_matches": found_jargon,
    }


def scan_cases(
    cases: list[dict[str, Any]],
    skills_dir: Path = SKILLS_DIR,
    agents_md_path: Path = AGENTS_MD,
) -> list[dict[str, Any]]:
    """Scan a list of cases against their respective SKILL.md bodies."""
    agents_text = agents_md_path.read_text(encoding="utf-8")
    skill_cache: dict[str, str] = {}
    findings: list[dict[str, Any]] = []
    for case in cases:
        sk = str(case["skill"])
        if sk not in skill_cache:
            skill_cache[sk] = load_skill_body(sk, skills_dir=skills_dir)
        findings.append(check_case_leakage(case, skill_cache[sk], agents_text))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check benchmark cases for lexical/jargon leakage.")
    parser.add_argument("--split", choices=["dev", "test", "legacy"], default="test")
    parser.add_argument("--suite", choices=["ab", "routing", "all"], default="all")
    args = parser.parse_args(argv)

    suites = ["ab", "routing"] if args.suite == "all" else [args.suite]
    files: list[Path] = []
    for su in suites:
        files.extend(discover_suite_files(su, split=args.split))
    if not files:
        print(f"No case files found for split={args.split}, suite={args.suite}")
        return 0

    cases = load_cases(files, verify=False)
    findings = scan_cases(cases)
    flagged = [f for f in findings if f["flagged"]]
    rate = len(flagged) / max(1, len(findings))
    print(f"Scanned {len(findings)} cases ({args.split}): {len(flagged)} flagged ({rate:.1%})")
    for f in flagged[:20]:
        print(f"  - {f['case_id']} ({f['skill']}): shingles={f['shingle_matches']}, jargon={f['jargon_matches']}")
    return 1 if rate > 0.10 else 0


if __name__ == "__main__":
    raise SystemExit(main())
