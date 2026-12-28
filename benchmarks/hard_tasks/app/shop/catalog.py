"""Products, stock, and coupons."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import audit, validation
from .errors import Conflict, NotFound

if TYPE_CHECKING:
    from . import Shop


def add_product(shop: Shop, sku: str, name: str, price: int, stock: int = 0, actor: str = "admin") -> None:
    validation.text(sku, "sku")
    validation.text(name, "name")
    validation.positive_int(price, "price", 100_000_000)
    if stock != 0:
        validation.positive_int(stock, "stock")
    with shop.db.transaction():
        added = shop.db.execute(
            "INSERT INTO products (sku, name, price, stock) VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING",
            (sku, name, price, stock),
        ).rowcount
        if not added:
            raise Conflict(f"product {sku} exists")
        audit.record(shop, actor, "product.added", {"sku": sku, "stock": stock}, shop.clock())


def get_product(shop: Shop, sku: str) -> dict[str, Any]:
    row = shop.db.one("SELECT * FROM products WHERE sku = ?", (sku,))
    if row is None:
        raise NotFound(f"no product {sku}")
    return dict(row)


def receive(shop: Shop, sku: str, qty: int, actor: str = "warehouse") -> int:
    """Add delivered units to the stock and return the new stock."""
    validation.positive_int(qty, "quantity")
    stock = get_product(shop, sku)["stock"] + qty
    now = shop.clock()
    with shop.db.transaction():
        shop.db.execute("UPDATE products SET stock = ? WHERE sku = ?", (stock, sku))
        audit.record(shop, actor, "stock.received", {"sku": sku, "qty": qty}, now)
    return stock


def add_coupon(shop: Shop, code: str, amount_off: int, max_uses: int, actor: str = "admin") -> None:
    validation.text(code, "code")
    validation.positive_int(amount_off, "amount_off", 100_000_000)
    validation.positive_int(max_uses, "max_uses")
    with shop.db.transaction():
        if shop.db.one("SELECT 1 FROM coupons WHERE code = ?", (code,)) is not None:
            raise Conflict(f"coupon {code} exists")
        shop.db.execute("INSERT INTO coupons (code, amount_off, max_uses) VALUES (?, ?, ?)", (code, amount_off, max_uses))
        audit.record(shop, actor, "coupon.added", {"code": code}, shop.clock())
