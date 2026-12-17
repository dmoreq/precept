"""Mine and sanitize 200 real-world user prompts (20 per Core 10 skill) from local agent logs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

from precept_bench.config import CASES_DIR, CORE_10_SKILLS, OUT_DIR

EXCLUDED_CONVS = {
    "55a3aaf3-cbea-4cfd-90f9-56bbd1864633",
    "58389d1d-7184-4dad-bbc6-b88419c554d9",
    "5daf799f-17da-4cd6-9ee9-4aa78f620f41",
    "67f551d5-f340-42ef-a39e-675262f18f85",
    "e6f1eb89-8955-4f7c-89b9-a3db9de6f464",
    "feb43076-5409-4375-9408-61e9e65b6eaf",
    "2eb4326d-06c2-4ad9-9df5-2b6149044859",
}

SKILL_REMAP = {
    "code-simplification": "code-minimalism",
    "code-smells": "codebase-minimalism",
    "python-concurrency": "python-pro",
    "python-patterns": "python-pro",
    "context7-mcp": "tech-research",
    "data-storytelling": "technical-reporting",
    "verify-and-stop": "debugging-and-error-recovery",
}

SKILL_PATH_RE = re.compile(r"skills/([a-z0-9]+(?:-[a-z0-9]+)*)/SKILL\.md")
USER_REQ_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)

_SANITIZE_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"/Users/[A-Za-z0-9._-]+(?:/[A-Za-z0-9._/@-]+)*"), "<local_path>"),
    (re.compile(r"/home/[A-Za-z0-9._-]+(?:/[A-Za-z0-9._/@-]+)*"), "<local_path>"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "<email>"),
    (re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{20,}|AKIA[0-9A-Z]{16})\b"), "<redacted_token>"),
    (re.compile(r"Bearer\s+[A-Za-z0-9._-]+"), "Bearer <redacted_token>"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "<ip_addr>"),
]

_DEFAULT_CRITERIA: dict[str, list[str]] = {
    "code-review": [
        "Directly addresses concrete defects, risks, or correctness in the provided artifact.",
        "Avoids speculative or false-positive claims without evidence.",
        "Keeps response structured and concise.",
    ],
    "engram-first": [
        "Uses targeted code-index/symbol lookup strategy rather than broad full-file guessing.",
        "Verifies exact locations or callers before making claims.",
        "Stays concise and actionable.",
    ],
    "algorithm-optimization": [
        "Defines or requests measurable target KPIs and a regression guardrail slice.",
        "Proposes concrete algorithmic/ranking/scoring improvements grounded in evidence.",
        "Avoids unmeasured guesswork.",
    ],
    "codebase-minimalism": [
        "Identifies concrete duplication, excess LOC, or structural smells across modules.",
        "Proposes a minimal consolidation/refactor plan without unsolicited edits.",
        "Preserves behavior and trust boundaries.",
    ],
    "doubt-driven-development": [
        "Challenges unstated assumptions, edge cases, and failure modes.",
        "Evaluates blast radius or rollback/migration risk explicitly.",
        "Keeps critique specific to the decision under review.",
    ],
    "code-minimalism": [
        "Chooses the simplest stdlib/native solution without over-engineering.",
        "Preserves edge-case correctness and trust-boundary safety.",
        "Stays brief and direct.",
    ],
    "python-pro": [
        "Uses idiomatic typed Python (3.12+ style, clean boundaries, proper concurrency/tooling).",
        "Handles errors and edge cases explicitly.",
        "Stays concise and runnable.",
    ],
    "tech-research": [
        "Compares relevant approaches/APIs with concrete trade-offs and constraints.",
        "Distinguishes verified facts from unverified claims.",
        "Gives a conditional, actionable recommendation.",
    ],
    "technical-reporting": [
        "Leads with clear outcome/metrics and structured comparison.",
        "Separates observed facts from recommendations.",
        "Follows concise, objective engineering prose without filler.",
    ],
    "python-testing": [
        "Writes focused, deterministic pytest tests covering edge/failure cases.",
        "Mocks only external boundaries and avoids flaky wall-clock sleeps.",
        "Verifies exact expected behavior.",
    ],
}


def sanitize_prompt(text: str) -> str:
    """Strip private paths, emails, tokens, and IP addresses from a mined user prompt."""
    out = re.sub(r"<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>", "", text, flags=re.DOTALL)
    out = re.sub(r"<CONTEXT_SUMMARY>.*?</CONTEXT_SUMMARY>", "", out, flags=re.DOTALL)
    out = re.sub(r"\s+", " ", out).strip()
    for pat, repl in _SANITIZE_RULES:
        out = pat.sub(repl, out)
    if len(out) > 1200:
        out = out[:1197].rstrip() + "..."
    return out


def _is_usable_prompt(text: str) -> bool:
    if len(text) < 30:
        return False
    low = text.lower()
    if low.startswith(("/", "tiếp", "continue", "ok", "yes", "done")):
        return False
    return True


def _extract_antigravity_prompts(home: Path, target_set: set[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = defaultdict(list)
    brain = home / ".gemini/antigravity/brain"
    if not brain.exists():
        return found
    for tf in sorted(brain.glob("*/.system_generated/logs/transcript.jsonl")):
        conv_id = tf.parent.parent.parent.name
        if conv_id in EXCLUDED_CONVS:
            continue
        try:
            lines = tf.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        session_skills: set[str] = set()
        user_prompts: list[str] = []
        for line in lines:
            if "SKILL.md" in line:
                ms = {SKILL_REMAP.get(m, m) for m in SKILL_PATH_RE.findall(line)}
                ms = {m for m in ms if m in target_set}
                if 1 <= len(ms) <= 3:
                    session_skills |= ms
            if "<USER_REQUEST>" in line:
                for m in USER_REQ_RE.findall(line):
                    clean = sanitize_prompt(m)
                    if _is_usable_prompt(clean):
                        user_prompts.append(clean)
        if session_skills and user_prompts:
            for p in user_prompts:
                for sk in session_skills:
                    found[sk].append(p)
    return found


def _extract_codex_prompts(home: Path, target_set: set[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = defaultdict(list)
    cdir = home / ".codex/sessions"
    if not cdir.exists():
        return found
    for jf in sorted(cdir.rglob("*.jsonl")):
        try:
            lines = jf.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        session_skills: set[str] = set()
        user_prompts: list[str] = []
        for line in lines:
            if "SKILL.md" in line:
                ms = {SKILL_REMAP.get(m, m) for m in SKILL_PATH_RE.findall(line)}
                ms = {m for m in ms if m in target_set}
                if 1 <= len(ms) <= 3:
                    session_skills |= ms
            try:
                obj = json.loads(line)
            except Exception:
                continue
            payload = obj.get("payload") if isinstance(obj, dict) else None
            if isinstance(payload, dict) and payload.get("role") == "user":
                content = payload.get("content")
                if isinstance(content, list):
                    txt = " ".join(str(c.get("text", "")) for c in content if isinstance(c, dict))
                else:
                    txt = str(content or "")
                clean = sanitize_prompt(txt)
                if _is_usable_prompt(clean) and not clean.startswith("# Global Agent Rules"):
                    user_prompts.append(clean)
        if session_skills and user_prompts:
            for p in user_prompts:
                for sk in session_skills:
                    found[sk].append(p)
    return found


def _extract_opencode_prompts(home: Path, target_set: set[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = defaultdict(list)
    oc_db = home / ".local/share/opencode/opencode.db"
    if not oc_db.exists():
        return found
    conn = sqlite3.connect(f"file:{oc_db}?mode=ro", uri=True)
    try:
        cur = conn.execute("SELECT session_id, data FROM session_part WHERE data LIKE '%SKILL.md%'")
        sess_skills: dict[str, set[str]] = defaultdict(set)
        for sid, raw in cur:
            if not isinstance(raw, str):
                continue
            ms = {SKILL_REMAP.get(m, m) for m in SKILL_PATH_RE.findall(raw)}
            ms = {m for m in ms if m in target_set}
            if 1 <= len(ms) <= 3:
                sess_skills[sid] |= ms
        for sid, sks in sess_skills.items():
            msgs = conn.execute(
                "SELECT data FROM session_part WHERE session_id=? ORDER BY ordinal LIMIT 6", (sid,)
            ).fetchall()
            for (raw,) in msgs:
                if isinstance(raw, str) and '"type":"text"' in raw.replace(" ", ""):
                    try:
                        d = json.loads(raw)
                        clean = sanitize_prompt(str(d.get("text", "")))
                        if _is_usable_prompt(clean):
                            for sk in sks:
                                found[sk].append(clean)
                            break
                    except Exception:
                        continue
    finally:
        conn.close()
    return found


def mine_candidates(
    out_path: Path = OUT_DIR / "labeling" / "real_cases_candidates.yaml",
    per_skill: int = 20,
    home: Path | None = None,
) -> dict[str, int]:
    """Mine and sanitize up to `per_skill` real user prompts for each Core 10 skill."""
    home = home or Path.home()
    target_set = set(CORE_10_SKILLS)
    pools: dict[str, list[str]] = defaultdict(list)

    for src_map in (
        _extract_antigravity_prompts(home, target_set),
        _extract_codex_prompts(home, target_set),
        _extract_opencode_prompts(home, target_set),
    ):
        for sk, items in src_map.items():
            pools[sk].extend(items)

    cases: list[dict[str, Any]] = []
    counts: dict[str, int] = {}
    for sk in CORE_10_SKILLS:
        seen_hashes: set[str] = set()
        deduped: list[str] = []
        for prompt in pools[sk]:
            sig = hashlib.sha256(prompt[:160].lower().encode("utf-8")).hexdigest()[:16]
            if sig not in seen_hashes:
                seen_hashes.add(sig)
                deduped.append(prompt)
        chosen = deduped[:per_skill]
        counts[sk] = len(chosen)
        slug = "".join(w[0] for w in sk.split("-"))
        for idx, prompt in enumerate(chosen, 1):
            cases.append(
                {
                    "case_id": f"real-{slug}-{idx:03d}",
                    "skill": sk,
                    "kind": "ab",
                    "type": "positive",
                    "source": "real_world_log",
                    "prompt": prompt,
                    "judge_criteria": list(_DEFAULT_CRITERIA[sk]),
                    "deterministic_checks": [{"type": "no_emoji"}],
                    "approved": True,
                }
            )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(yaml.safe_dump({"cases": cases}, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return counts


def import_approved_cases(approved_yaml: Path, test_ab_dir: Path = CASES_DIR / "test" / "ab") -> dict[str, int]:
    """Merge user-approved real cases into test/ab/<skill>.yaml."""
    raw = yaml.safe_load(approved_yaml.read_text(encoding="utf-8")) or {}
    by_skill: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in raw.get("cases", []):
        if c.get("approved", True) is False:
            continue
        item = {k: v for k, v in c.items() if k != "approved"}
        by_skill[str(item["skill"])].append(item)

    added: dict[str, int] = {}
    for sk, new_cases in sorted(by_skill.items()):
        target = test_ab_dir / f"{sk}.yaml"
        existing = yaml.safe_load(target.read_text(encoding="utf-8")) if target.exists() else {"skill": sk, "kind": "ab", "split": "test", "cases": []}
        cur_ids = {c["case_id"] for c in existing.get("cases", [])}
        n_add = 0
        for nc in new_cases:
            if nc["case_id"] not in cur_ids:
                existing["cases"].append(nc)
                cur_ids.add(nc["case_id"])
                n_add += 1
        target.write_text(yaml.safe_dump(existing, sort_keys=False, allow_unicode=True), encoding="utf-8")
        added[sk] = n_add
    return added


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mine sanitized real-world Core 10 cases or import approved ones.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    m = sub.add_parser("mine")
    m.add_argument("--out", type=Path, default=OUT_DIR / "labeling" / "real_cases_candidates.yaml")
    m.add_argument("--per-skill", type=int, default=20)

    imp = sub.add_parser("import-approved")
    imp.add_argument("approved_yaml", type=Path)
    imp.add_argument("--test-ab-dir", type=Path, default=CASES_DIR / "test" / "ab")

    args = parser.parse_args(argv)
    if args.cmd == "mine":
        counts = mine_candidates(out_path=args.out, per_skill=args.per_skill)
        print(f"Mined {sum(counts.values())} sanitized candidate cases -> {args.out}")
        for sk, cnt in counts.items():
            print(f"  {sk:28s}: {cnt}/{args.per_skill}")
        return 0

    added = import_approved_cases(args.approved_yaml, test_ab_dir=args.test_ab_dir)
    print(f"Imported {sum(added.values())} approved real cases -> {args.test_ab_dir}")
    for sk, cnt in added.items():
        print(f"  {sk:28s}: +{cnt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
