"""Stratified dev/test splitter for blind incoming cases (seed=20261216)."""

from __future__ import annotations

import argparse
import random
from collections import defaultdict
from typing import Any

import yaml

from precept_bench.config import CASES_DIR, CORE_10_SKILLS

INCOMING_DIR = CASES_DIR / "_incoming"


def stratified_split(
    cases: list[dict[str, Any]],
    n_dev: int,
    n_test: int,
    seed: int = 20261216,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split cases into (dev, test) preserving type proportions deterministically."""
    rng = random.Random(seed)
    by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in cases:
        by_type[str(c["type"])].append(c)

    total = len(cases)
    if total < n_dev + n_test:
        raise ValueError(f"Need at least {n_dev + n_test} cases, got {total}")

    dev: list[dict[str, Any]] = []
    test: list[dict[str, Any]] = []
    rem_pool: list[dict[str, Any]] = []

    for ctype in sorted(by_type):
        group = list(by_type[ctype])
        rng.shuffle(group)
        k_dev = round(n_dev * len(group) / total)
        k_test = round(n_test * len(group) / total)
        dev.extend(group[:k_dev])
        test.extend(group[k_dev : k_dev + k_test])
        rem_pool.extend(group[k_dev + k_test :])

    rng.shuffle(rem_pool)
    while len(dev) < n_dev and rem_pool:
        dev.append(rem_pool.pop())
    while len(test) < n_test and rem_pool:
        test.append(rem_pool.pop())
    if len(dev) > n_dev:
        overflow = dev[n_dev:]
        dev = dev[:n_dev]
        test.extend(overflow)
    if len(test) > n_test:
        test = test[:n_test]
    return dev, test


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Split incoming blind cases into dev/test.")
    parser.add_argument("--seed", type=int, default=20261216)
    args = parser.parse_args(argv)

    core_set = set(CORE_10_SKILLS)

    # Split AB
    ab_in = INCOMING_DIR / "ab"
    if ab_in.is_dir():
        for path in sorted(ab_in.glob("*.yaml")):
            skill = path.stem
            items = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("cases", [])
            n_dev, n_test = (30, 80) if skill in core_set else (6, 15)
            dev, test = stratified_split(items, n_dev=n_dev, n_test=n_test, seed=args.seed)

            dev_out = CASES_DIR / "dev" / "ab" / f"{skill}.yaml"
            test_out = CASES_DIR / "test" / "ab" / f"{skill}.yaml"
            dev_out.parent.mkdir(parents=True, exist_ok=True)
            test_out.parent.mkdir(parents=True, exist_ok=True)

            dev_out.write_text(yaml.safe_dump({"cases": dev}, sort_keys=False, allow_unicode=True), encoding="utf-8")
            test_text = yaml.safe_dump({"cases": test}, sort_keys=False, allow_unicode=True)
            if skill in core_set:
                test_text += (
                    "\n# TODO(user): Append 20 real-world user cases here before locking prereg-v1 "
                    "(target total = 100 items for confirmatory H2).\n"
                )
            test_out.write_text(test_text, encoding="utf-8")

    # Split Routing
    rt_in = INCOMING_DIR / "routing"
    if rt_in.is_dir():
        for path in sorted(rt_in.glob("*.yaml")):
            skill = path.stem
            items = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("cases", [])
            dev, test = stratified_split(items, n_dev=8, n_test=8, seed=args.seed)
            dev_out = CASES_DIR / "dev" / "routing" / f"{skill}.yaml"
            test_out = CASES_DIR / "test" / "routing" / f"{skill}.yaml"
            dev_out.parent.mkdir(parents=True, exist_ok=True)
            test_out.parent.mkdir(parents=True, exist_ok=True)
            dev_out.write_text(yaml.safe_dump({"cases": dev}, sort_keys=False, allow_unicode=True), encoding="utf-8")
            test_out.write_text(yaml.safe_dump({"cases": test}, sort_keys=False, allow_unicode=True), encoding="utf-8")

    print("Split complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
