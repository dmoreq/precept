"""Auto-refresh Kaggle Model Proxy token when .env is older than 50 minutes."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

from dotenv import load_dotenv

from precept_bench.config import BENCH_DIR

TOKEN_MAX_AGE_SECONDS = 50 * 60


def ensure_fresh_proxy_auth(
    env_file: Path = BENCH_DIR / ".env",
    max_age_seconds: int = TOKEN_MAX_AGE_SECONDS,
    force: bool = False,
) -> bool:
    """Refresh proxy token via `kaggle benchmarks auth -y` if missing or stale. Returns True if refreshed."""
    needs_refresh = force or not env_file.is_file()
    if not needs_refresh:
        age = time.time() - env_file.stat().st_mtime
        needs_refresh = age > max_age_seconds

    if needs_refresh:
        proc = subprocess.run(
            ["kaggle", "benchmarks", "auth", "-y", "--env-file", str(env_file)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Failed to refresh Kaggle proxy auth (exit {proc.returncode})")
        load_dotenv(env_file, override=True)
        return True

    load_dotenv(env_file, override=False)
    return False
