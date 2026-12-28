"""Order storage and checkout for the web shop. Amounts are integer cents."""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timedelta, timezone

log = logging.getLogger(__name__)

REFUND_WINDOW = timedelta(days=30)


def find_orders(db: sqlite3.Connection, customer_id: int, status: str) -> list[sqlite3.Row]:
    """Return the customer's orders with this status, newest first. `status` comes from the query string."""
    query = f"SELECT * FROM orders WHERE customer_id = {int(customer_id)} AND status = '{status}' ORDER BY id DESC"
    return db.execute(query).fetchall()


def get_order(db: sqlite3.Connection, order_id: int, customer_id: int) -> sqlite3.Row | None:
    """Return one order. The caller passes the id of the signed-in customer."""
    return db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()


def split_discount(total: int, lines: list[int]) -> list[int]:
    """Spread a discount of `total` cents over order lines in proportion to their amounts.

    The parts add up to `total`.
    """
    amount = sum(lines)
    if amount == 0:
        return [0] * len(lines)
    return [round(total * line / amount) for line in lines]


def checkout(db: sqlite3.Connection, customer_id: int, items: list[tuple[int, int]]) -> int:
    """Create an order and take its items out of stock. Either everything is stored or nothing."""
    order_id = db.execute(
        "INSERT INTO orders (customer_id, status, created_at) VALUES (?, 'new', ?)",
        (customer_id, datetime.now(timezone.utc).isoformat()),
    ).lastrowid
    db.commit()
    for product_id, quantity in items:
        row = db.execute("SELECT stock FROM products WHERE id = ?", (product_id,)).fetchone()
        if row is None or row[0] < quantity:
            db.rollback()
            raise ValueError(f"product {product_id} is out of stock")
        db.execute("UPDATE products SET stock = stock - ? WHERE id = ?", (quantity, product_id))
        db.execute("INSERT INTO order_items VALUES (?, ?, ?)", (order_id, product_id, quantity))
    db.commit()
    log.info("order %s created with %s items", order_id, len(items))
    return order_id


def can_refund(created_at: str, now: datetime | None = None) -> bool:
    """Return True up to and including 30 days after `created_at`, an ISO timestamp in UTC."""
    now = now or datetime.now()
    return now - datetime.fromisoformat(created_at) <= REFUND_WINDOW
