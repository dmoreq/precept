"""Download and verify the pinned third-party fixture app (no code is vendored in this repo)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from urllib.request import urlopen

from precept_bench.agentic import FIXTURE_DIR

LOCK_PATH = Path(__file__).with_name("fixtures.lock.json")
RAW_URL = "https://raw.githubusercontent.com/{repo}/{commit}/{prefix}{path}"
FETCH_TIMEOUT_S = 30


class FixtureIntegrityError(RuntimeError):
    """A downloaded or cached fixture file does not match its pinned SHA-256."""


def load_lock(lock_path: Path = LOCK_PATH) -> dict:
    return json.loads(lock_path.read_text(encoding="utf-8"))


def _http_get(url: str) -> bytes:
    with urlopen(url, timeout=FETCH_TIMEOUT_S) as response:  # noqa: S310 - https URL built from the pinned lock
        return response.read()


def fetch_fixtures(
    dest: Path = FIXTURE_DIR,
    lock_path: Path = LOCK_PATH,
    get: Callable[[str], bytes] = _http_get,
) -> int:
    """Download every locked file into `dest`, verifying hashes before writing. Returns the file count."""
    lock = load_lock(lock_path)
    for rel, expected in lock["files"].items():
        data = get(RAW_URL.format(repo=lock["repo"], commit=lock["commit"], prefix=lock["prefix"], path=rel))
        digest = hashlib.sha256(data).hexdigest()
        if digest != expected:
            raise FixtureIntegrityError(f"{rel}: sha256 {digest} != pinned {expected}")
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return len(lock["files"])


def verify_fixtures(dest: Path = FIXTURE_DIR, lock_path: Path = LOCK_PATH) -> None:
    """Raise FixtureIntegrityError when any locked file is missing or changed."""
    for rel, expected in load_lock(lock_path)["files"].items():
        path = dest / rel
        if not path.is_file():
            raise FixtureIntegrityError(f"{rel}: missing; run `python -m precept_bench.agentic fetch`")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise FixtureIntegrityError(f"{rel}: content differs from the pinned fixture")
