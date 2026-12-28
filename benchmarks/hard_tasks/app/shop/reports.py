"""Daily sales report with a cache."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, time
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

if TYPE_CHECKING:
    from . import Shop

DAY_S = 86_400


def daily(shop: Shop, day: date) -> dict[str, int]:
    """Report of one day.

    `orders`, `units`, and `gross` cover the orders placed on that day, `cancelled` is the total of the orders
    cancelled on that day, and `net` is `gross - cancelled`. Amounts are order totals in cents.
    """
    cached = shop.db.one("SELECT body FROM report_cache WHERE day = ?", (day.isoformat(),))
    if cached is not None:
        return json.loads(cached["body"])
    start = _day_start(shop, day)
    end = start + DAY_S
    placed = shop.db.one(
        "SELECT COUNT(DISTINCT o.id) AS orders, COALESCE(SUM(l.qty), 0) AS units, COALESCE(SUM(o.total), 0) AS gross "
        "FROM orders o JOIN order_lines l ON l.order_id = o.id WHERE o.placed_at BETWEEN ? AND ?",
        (start, end),
    )
    cancelled = shop.db.one(
        "SELECT COALESCE(SUM(total), 0) AS total FROM orders WHERE cancelled_at BETWEEN ? AND ?", (start, end)
    )["total"]
    report = {**dict(placed), "cancelled": cancelled, "net": placed["gross"] - cancelled}
    shop.db.execute("INSERT OR REPLACE INTO report_cache (day, body) VALUES (?, ?)", (day.isoformat(), json.dumps(report)))
    return report


def invalidate(shop: Shop, at: int) -> None:
    """Drop the cached report of the day that contains `at`. Call it inside the transaction of the change."""
    day = datetime.fromtimestamp(at, UTC).date()
    shop.db.execute("DELETE FROM report_cache WHERE day = ?", (day.isoformat(),))


def _day_start(shop: Shop, day: date) -> int:
    return int(datetime.combine(day, time(), tzinfo=ZoneInfo(shop.timezone)).timestamp())
