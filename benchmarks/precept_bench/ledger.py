"""Content-addressed SQLite ledger for caching LLM responses, seeds, and real usage."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from precept_bench.config import LEDGER_PATH


@dataclass(frozen=True)
class LedgerEntry:
    """Cached LLM response entry."""

    cache_key: str
    model: str
    response: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    created_at: str


def make_cache_key(
    system_prompt: str,
    user_prompt: str,
    model: str,
    params: dict[str, Any] | None = None,
) -> str:
    """Compute deterministic SHA-256 cache key including seed and inference params."""
    normalized_params = dict(params or {})
    normalized_params.setdefault("seed", 0)
    normalized_params.setdefault("temperature", 0)
    payload = json.dumps(
        {
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "model": model,
            "params": normalized_params,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class Ledger:
    """SQLite-backed response cache keyed by SHA-256 of prompt, model, seed, and params."""

    def __init__(self, db_path: Path = LEDGER_PATH) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS responses (
                cache_key TEXT PRIMARY KEY,
                model TEXT NOT NULL,
                response TEXT NOT NULL,
                input_tokens INTEGER NOT NULL,
                output_tokens INTEGER NOT NULL,
                cost_usd REAL NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def get(self, cache_key: str) -> LedgerEntry | None:
        """Return cached entry if present, otherwise None."""
        row = self._conn.execute(
            "SELECT cache_key, model, response, input_tokens, output_tokens, cost_usd, created_at "
            "FROM responses WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
        if row is None:
            return None
        return LedgerEntry(*row)

    def put(
        self,
        cache_key: str,
        model: str,
        response: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cost_usd: float = 0.0,
    ) -> LedgerEntry:
        """Insert or update a response entry in the ledger."""
        created_at = datetime.now(timezone.utc).isoformat()
        self._conn.execute(
            """
            INSERT OR REPLACE INTO responses
                (cache_key, model, response, input_tokens, output_tokens, cost_usd, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (cache_key, model, response, input_tokens, output_tokens, cost_usd, created_at),
        )
        self._conn.commit()
        return LedgerEntry(cache_key, model, response, input_tokens, output_tokens, cost_usd, created_at)

    def close(self) -> None:
        """Close SQLite connection."""
        self._conn.close()
