"""Audit trail."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import Shop


def record(shop: Shop, actor: str, action: str, detail: dict[str, Any], at: int) -> None:
    """Add one row. Call it inside the transaction of the change."""
    shop.db.execute(
        "INSERT INTO audit (at, actor, action, detail) VALUES (?, ?, ?, ?)",
        (at, actor, action, json.dumps(detail, sort_keys=True)),
    )
