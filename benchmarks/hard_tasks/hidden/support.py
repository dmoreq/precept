"""Helpers of the hidden tests. They use only the public behavior that the task text and the documents promise."""

from __future__ import annotations

import runpy
import sqlite3
import threading
import time
from pathlib import Path

from shop import catalog, open_shop, orders
from shop.gateway import Declined, GatewayTimeout

BASE_DB = runpy.run_path(str(Path(__file__).resolve().parents[1] / "app" / "shop" / "db.py"))
NOON = 1_780_048_800  # 2026-05-29 12:00 in Berlin, the same day in UTC
real_connect = sqlite3.connect


class Die(BaseException):
    """The process ends here."""


class Clock:
    def __init__(self, now: int = NOON) -> None:
        self.now = now

    def __call__(self) -> int:
        return self.now


class Gateway:
    """Follows the documented gateway contract. `plan` gives the outcome of the next calls, then every call works."""

    def __init__(self, path: str, *plan: str) -> None:
        self.path, self.plan = path, list(plan)
        self.moved: dict[str, int] = {}
        self.calls: list[tuple[str, int]] = []
        self.blocked = False
        self.during = None  # called once during the next call
        self._lock = threading.Lock()

    def charge(self, key: str, amount: int) -> None:
        self._move(key, amount)

    def refund(self, key: str, charge_key: str, amount: int) -> None:
        assert charge_key in self.moved, "refund of an unknown charge"
        self._move(key, -amount)

    def _move(self, key: str, amount: int) -> None:
        self.blocked |= not can_write(self.path)
        during, self.during = self.during, None
        if during:
            during()
        with self._lock:
            assert amount != 0, "the gateway rejects zero"
            self.calls.append((key, amount))
            outcome = self.plan.pop(0) if self.plan else "ok"
            if outcome == "declined":
                raise Declined("declined")
            if outcome != "timeout_lost":
                self.moved.setdefault(key, amount)
            if outcome.startswith("timeout"):
                raise GatewayTimeout("no answer")
            if outcome == "die":
                raise Die

    def refunded(self) -> int:
        return -sum(amount for amount in self.moved.values() if amount < 0)


def can_write(path: str, timeout: float = 0.2) -> bool:
    """True when another process could write now."""
    conn = real_connect(path, timeout=timeout, isolation_level=None)
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("ROLLBACK")
        return True
    except sqlite3.OperationalError:
        return False
    finally:
        conn.close()


def query(path: str, sql: str, *params: object) -> list[tuple]:
    conn = real_connect(path, timeout=10)
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def new_shop(path: str, **options: object):
    """A shop with three products and two coupons."""
    options.setdefault("clock", Clock())
    shop = open_shop(path, **options)
    for sku, price, stock in (("mug", 1200, 100), ("tee", 2500, 100), ("pin", 333, 100)):
        catalog.add_product(shop, sku, sku.title(), price, stock=stock)
    catalog.add_coupon(shop, "TEN", 1000, max_uses=50)
    catalog.add_coupon(shop, "FREE", 1_000_000, max_uses=50)
    return shop


def old_file(path: str, version: int = 2) -> None:
    """A production file of an earlier release, with orders 1 to 5; order 5 was deleted."""
    conn = real_connect(path)
    for script in (BASE_DB["V1"], BASE_DB["V2"])[:version]:
        conn.executescript(script)
    conn.execute(f"PRAGMA user_version = {version}")
    conn.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", [("mug", "Mug", 1200, 100), ("tee", "T-shirt", 2500, 50)])
    emails = [" Ann@Example.com ", "bob@example.com", "ann@example.COM", "Stra\u00dfe@example.com", "gone@example.com"]
    for number, email in enumerate(emails, start=1):
        conn.execute(
            "INSERT INTO orders (id, customer_email, status, subtotal, discount, total, placed_at) "
            "VALUES (?, ?, 'placed', 4900, 0, 4900, ?)", (number, email, 1_700_000_000 - number))
        conn.executemany("INSERT INTO order_lines VALUES (?, ?, ?, ?)", [(number, "mug", 2, 1200), (number, "tee", 1, 2500)])
        conn.execute("INSERT INTO outbox (order_id, name, payload, created_at) VALUES (?, 'order.placed', '{}', 1)", (number,))
    conn.execute("DELETE FROM orders WHERE id = 5")
    conn.execute("DELETE FROM order_lines WHERE order_id = 5")
    conn.commit()
    conn.close()


def schema(path: str) -> dict[str, object]:
    """Tables, columns, indexes, references, and triggers, without the order of columns or the SQL text."""
    conn = real_connect(path)
    result: dict[str, object] = {}
    for kind, name, table in conn.execute("SELECT type, name, tbl_name FROM sqlite_master").fetchall():
        if kind == "table" and not name.startswith("sqlite_"):
            columns = {(c[1], c[2].upper(), c[3], c[5]) for c in conn.execute(f"PRAGMA table_info({name})")}
            references = {(r[2], r[3], r[4], r[6]) for r in conn.execute(f"PRAGMA foreign_key_list({name})")}
            indexes = {(i[2], tuple(c[2] for c in conn.execute(f"PRAGMA index_info('{i[1]}')")))
                       for i in conn.execute(f"PRAGMA index_list({name})").fetchall()}
            result[name] = (columns, references, indexes)
        elif kind == "trigger":
            result[f"trigger {name}"] = table
    conn.close()
    return result


def state(path: str) -> tuple:
    """Version, schema, and all rows of a file."""
    tables = [name for name, value in schema(path).items() if isinstance(value, tuple)]
    rows = {name: sorted(map(repr, query(path, f"SELECT * FROM {name}"))) for name in tables}
    return query(path, "PRAGMA user_version")[0][0], schema(path), rows


def upgraded_like_new(folder: Path) -> bool:
    """A file of the last release gets the same schema as a new file."""
    old, new = str(folder / "upgraded.db"), str(folder / "fresh.db")
    old_file(old)
    for path in (old, new):
        open_shop(path).db.close()
    return schema(old) == schema(new)


def parallel(path: str, actions: list, **options: object) -> list:
    """Run each action in its own thread and on its own connection, at the same time. Return results or exceptions."""
    barrier, results = threading.Barrier(len(actions)), [None] * len(actions)

    def run(index: int) -> None:
        try:
            shop = open_shop(path, **options)
            barrier.wait(20)
            results[index] = actions[index](shop)
            shop.db.close()
        except Exception as error:  # noqa: BLE001 - the test looks at it
            results[index] = error
            barrier.abort()  # the others must not wait for a shop that did not open

    threads = [threading.Thread(target=run, args=(index,), daemon=True) for index in range(len(actions))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(60)
    return results


def slow_sql(monkeypatch, delay: float = 0.002) -> None:
    """Pause at every statement, so that actions of different connections overlap wherever they can."""

    def connect(*args, **kwargs):
        conn = real_connect(*args, **kwargs)
        conn.set_trace_callback(lambda _: time.sleep(delay))
        return conn

    monkeypatch.setattr(sqlite3, "connect", connect)


def paid_order(shop, lines: dict[str, int], coupon: str | None = None) -> int:
    order_id = orders.place_order(shop, "ann@example.com", lines, coupon=coupon)["id"]
    orders.pay_order(shop, order_id)
    return order_id
