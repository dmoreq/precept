"""Benchmark case loading, split discovery, and SHA-256 lock verification."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

from precept_bench.catalog import load_catalog
from precept_bench.config import CASES_DIR, LOCK_FILE, EXTERNAL_SKILLS

VALID_KINDS = {"routing", "ab", "tool_trace"}
VALID_TYPES = {"positive", "near_miss", "negative_guard", "healthy_guard"}
VALID_SPLITS = {"dev", "test", "legacy"}


def sha256_file(path: Path) -> str:
    """Return hex SHA-256 digest of file bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def discover_suite_files(
    suite: str,
    split: str = "test",
    skills: list[str] | None = None,
    cases_dir: Path = CASES_DIR,
) -> list[Path]:
    """Return sorted YAML case files for suite ('routing'|'ab') and split ('dev'|'test'|'legacy')."""
    if split not in VALID_SPLITS:
        raise ValueError(f"Unknown split: {split}")

    if split == "legacy":
        if suite == "routing":
            target = cases_dir / "dev" / "legacy" / "routing.yaml"
            return [target] if target.is_file() else []
        if suite == "ab":
            pilot_dir = cases_dir / "dev" / "legacy" / "pilot"
            files = sorted(pilot_dir.glob("*.yaml")) if pilot_dir.is_dir() else []
        else:
            raise ValueError(f"Unknown suite: {suite}")
    else:
        if suite not in ("routing", "ab"):
            raise ValueError(f"Unknown suite: {suite}")
        target_dir = cases_dir / split / suite
        if not target_dir.is_dir():
            return []
        files = sorted(target_dir.glob("*.yaml"))

    if skills:
        skill_set = set(skills)
        files = [f for f in files if f.stem in skill_set]
    return files


def write_lock(paths: list[Path], lock_file: Path = LOCK_FILE, base_dir: Path = CASES_DIR) -> dict[str, str]:
    """Compute SHA-256 hashes for case files and write LOCK.json."""
    existing: dict[str, str] = {}
    if lock_file.is_file():
        existing = json.loads(lock_file.read_text(encoding="utf-8"))
    for path in paths:
        rel = path.resolve().relative_to(base_dir.resolve()).as_posix()
        existing[rel] = sha256_file(path)
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    lock_file.write_text(json.dumps(existing, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return existing


def verify_lock(paths: list[Path], lock_file: Path = LOCK_FILE, base_dir: Path = CASES_DIR) -> None:
    """Raise ValueError if LOCK.json is missing or any case file hash mismatches."""
    if not lock_file.is_file():
        raise ValueError(f"Lock file missing: {lock_file}. Review cases and run 'cases lock' first.")
    locked: dict[str, str] = json.loads(lock_file.read_text(encoding="utf-8"))
    for path in paths:
        rel = path.resolve().relative_to(base_dir.resolve()).as_posix()
        if rel not in locked:
            raise ValueError(f"Case file {rel} is not recorded in {lock_file}")
        actual = sha256_file(path)
        if actual != locked[rel]:
            raise ValueError(f"Hash mismatch for {rel}: expected {locked[rel]}, got {actual}")


def load_cases(
    paths: list[Path],
    verify: bool = True,
    lock_file: Path = LOCK_FILE,
    base_dir: Path = CASES_DIR,
    include_external: bool = False,
) -> list[dict[str, Any]]:
    """Load and validate cases, enforcing LOCK.json when verify=True and skipping external-skill cases by default."""
    if not paths:
        raise ValueError("No case files provided")
    if verify:
        verify_lock(paths, lock_file=lock_file, base_dir=base_dir)

    cases: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for path in paths:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        items = raw.get("cases", []) if isinstance(raw, dict) else raw
        if not isinstance(items, list):
            raise ValueError(f"Invalid case list in {path}")
        for item in items:
            if not isinstance(item, dict) or "case_id" not in item:
                continue
            cid = str(item["case_id"])
            if cid in seen_ids:
                raise ValueError(f"Duplicate case_id: {cid}")
            seen_ids.add(cid)
            kind = str(item["kind"])
            ctype = str(item["type"])
            if kind not in VALID_KINDS:
                raise ValueError(f"Invalid kind '{kind}' in {cid}")
            if ctype not in VALID_TYPES:
                raise ValueError(f"Invalid type '{ctype}' in {cid}")
            if include_external or not _is_external_case(item):
                cases.append(item)
    return cases


def _case_skills(case: dict[str, Any]) -> set[str]:
    """Return the skills a case depends on: its owner and its expected routing answer."""
    return {str(case[key]) for key in ("skill", "expected_skill") if case.get(key)} - {"none"}


def _is_external_case(case: dict[str, Any]) -> bool:
    return not _case_skills(case).isdisjoint(EXTERNAL_SKILLS)


def validate_case_skills(cases: list[dict[str, Any]], catalog: list[dict[str, str]]) -> None:
    """Raise ValueError if any case names a skill missing from the catalog, so no call is spent on it."""
    names = {item["name"] for item in catalog}
    missing = sorted({skill for case in cases for skill in _case_skills(case) - names})
    if missing:
        raise ValueError(
            f"Cases reference skills missing from the catalog: {missing}. "
            "Restore the skill or add it to EXTERNAL_SKILLS in config.py."
        )


def verify_suites() -> None:
    """Check hashes and catalog consistency of the dev and test suites, then print case counts."""
    catalog = load_catalog()
    for split in ("dev", "test"):
        for suite in ("ab", "routing"):
            every = load_cases(discover_suite_files(suite, split=split), include_external=True)
            active = [case for case in every if not _is_external_case(case)]
            validate_case_skills(active, catalog)
            print(f"{split}/{suite}: {len(active)} active, {len(every) - len(active)} skipped")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage benchmark case locks.")
    sub = parser.add_subparsers(dest="command", required=True)
    lock_cmd = sub.add_parser("lock", help="Record SHA-256 hashes of approved case files.")
    lock_cmd.add_argument("--split", choices=["dev", "test", "all"], default="test")
    lock_cmd.add_argument("--suite", choices=["routing", "ab", "all"], default="all")
    sub.add_parser("verify", help="Check locked hashes and that every active case names a current skill.")
    args = parser.parse_args(argv)

    if args.command == "verify":
        verify_suites()
    elif args.command == "lock":
        splits = ["dev", "test"] if args.split == "all" else [args.split]
        suites = ["routing", "ab"] if args.suite == "all" else [args.suite]
        files: list[Path] = []
        for sp in splits:
            for su in suites:
                files.extend(discover_suite_files(su, split=sp))
        if not files:
            raise SystemExit("No case files found to lock.")
        locked = write_lock(files)
        print(f"Locked {len(locked)} file(s) in {LOCK_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
