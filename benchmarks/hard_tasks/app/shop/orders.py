"""Orders: place, pay, cancel.

Status: `placed` -> `paying` -> `paid`, or `placed` -> `cancelled`. `paying` means that a charge was started and
its result is not known yet; `pay_order` can be called again and uses the same idempotency key.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import audit, catalog, outbox, reports, validation
from .errors import Conflict, NotFound
from .gateway import Declined

if TYPE_CHECKING:
    from . import Shop


def charge_key(order_id: int) -> str:
    return f"order-{order_id}"


def get_order(shop: Shop, order_id: int) -> dict[str, Any]:
    row = shop.db.one("SELECT * FROM orders WHERE id = ?", (order_id,))
    if row is None:
        raise NotFound(f"no order {order_id}")
    lines = shop.db.all("SELECT sku, qty, unit_price FROM order_lines WHERE order_id = ? ORDER BY sku", (order_id,))
    return {**dict(row), "lines": [dict(line) for line in lines]}


def place_order(
    shop: Shop, customer_email: str, lines: dict[str, int], coupon: str | None = None, actor: str = "web"
) -> dict[str, Any]:
    """Take the stock and the coupon use, and store the order with its prices of this moment."""
    validation.text(customer_email, "customer_email")
    lines = validation.quantities(lines)
    products = {sku: catalog.get_product(shop, sku) for sku in lines}
    for sku, qty in lines.items():
        if products[sku]["stock"] < qty:
            raise Conflict(f"not enough stock of {sku}")
    subtotal = sum(products[sku]["price"] * qty for sku, qty in lines.items())
    discount = _coupon_discount(shop, coupon, subtotal) if coupon is not None else 0
    now = shop.clock()
    with shop.db.transaction():
        order_id = shop.db.execute(
            "INSERT INTO orders (customer_email, status, subtotal, discount, total, placed_at, coupon) "
            "VALUES (?, 'placed', ?, ?, ?, ?, ?)",
            (customer_email, subtotal, discount, subtotal - discount, now, coupon),
        ).lastrowid
        for sku, qty in lines.items():
            shop.db.execute("UPDATE products SET stock = ? WHERE sku = ?", (products[sku]["stock"] - qty, sku))
            shop.db.execute(
                "INSERT INTO order_lines (order_id, sku, qty, unit_price) VALUES (?, ?, ?, ?)",
                (order_id, sku, qty, products[sku]["price"]),
            )
        if coupon is not None:
            shop.db.execute("UPDATE coupons SET used = used + 1 WHERE code = ?", (coupon,))
        _changed(shop, order_id, "order.placed", actor, now)
        reports.invalidate(shop, now)
    return get_order(shop, order_id)


def _coupon_discount(shop: Shop, code: str, subtotal: int) -> int:
    row = shop.db.one("SELECT * FROM coupons WHERE code = ?", (code,))
    if row is None:
        raise NotFound(f"no coupon {code}")
    if row["used"] >= row["max_uses"]:
        raise Conflict(f"coupon {code} is used up")
    return min(row["amount_off"], subtotal)


def pay_order(shop: Shop, order_id: int, actor: str = "web") -> dict[str, Any]:
    """Charge the customer. Paying a paid order again changes nothing."""
    order = get_order(shop, order_id)
    if order["status"] == "paid":
        return order
    if order["status"] == "cancelled":
        raise Conflict(f"order {order_id} is cancelled")
    _set_status(shop, order_id, "paying")
    if order["total"] > 0:
        try:
            shop.gateway.charge(charge_key(order_id), order["total"])
        except Declined:
            _set_status(shop, order_id, "placed")
            raise
    with shop.db.transaction():
        _set_status(shop, order_id, "paid")
        _changed(shop, order_id, "order.paid", actor, shop.clock())
    return get_order(shop, order_id)


def cancel_order(shop: Shop, order_id: int, actor: str = "web") -> dict[str, Any]:
    """Cancel an unpaid order."""
    order = get_order(shop, order_id)
    if order["status"] != "placed":
        raise Conflict(f"order {order_id} is {order['status']}")
    now = shop.clock()
    with shop.db.transaction():
        shop.db.execute("UPDATE orders SET status = 'cancelled', cancelled_at = ? WHERE id = ?", (now, order_id))
        for line in order["lines"]:
            shop.db.execute("UPDATE products SET stock = stock + ? WHERE sku = ?", (line["qty"], line["sku"]))
        if order["coupon"] is not None:
            shop.db.execute("UPDATE coupons SET used = used - 1 WHERE code = ?", (order["coupon"],))
        _changed(shop, order_id, "order.cancelled", actor, now)
        reports.invalidate(shop, order["placed_at"])
    return get_order(shop, order_id)


def _set_status(shop: Shop, order_id: int, status: str) -> None:
    shop.db.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))


def _changed(shop: Shop, order_id: int, name: str, actor: str, at: int) -> None:
    """Audit row and event of one status change."""
    audit.record(shop, actor, name, {"order_id": order_id}, at)
    outbox.add(shop, order_id, name, {"order_id": order_id}, at)
