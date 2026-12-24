"""Events for other systems. An event is stored with the change that caused it and delivered later."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import Shop


def add(shop: Shop, order_id: int, name: str, payload: dict[str, Any], at: int) -> None:
    """Store one event. Call it inside the transaction of the change."""
    shop.db.execute(
        "INSERT INTO outbox (order_id, name, payload, created_at) VALUES (?, ?, ?, ?)",
        (order_id, name, json.dumps(payload, sort_keys=True), at),
    )


def pending(shop: Shop) -> list[dict[str, Any]]:
    """Events that are not delivered yet, oldest first."""
    rows = shop.db.all("SELECT * FROM outbox WHERE delivered_at IS NULL ORDER BY id")
    return [event_view(row) for row in rows]


def event_view(row: Any) -> dict[str, Any]:
    return {"id": row["id"], "order_id": row["order_id"], "name": row["name"], "payload": json.loads(row["payload"])}
