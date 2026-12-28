"""Customers table and migration. Each docstring quotes the sentence that the test checks."""

import shutil
import sqlite3

import pytest
import support
from shop import open_shop, orders
from shop.errors import SchemaError


@pytest.fixture
def old(tmp_path):
    path = str(tmp_path / "old.db")
    support.old_file(path)
    return path


def customers(path):
    return support.query(path, "SELECT email, email_key, created_at FROM customers ORDER BY id")


class TestTask:
    def test_customers_of_old_orders(self, old):
        """`email` is the spelling of the customer's first order (lowest order id) without surrounding whitespace."""
        open_shop(old).db.close()
        assert sorted(customers(old)) == [
            ("Ann@Example.com", "ann@example.com", 1_699_999_999), ("Stra\u00dfe@example.com", "strasse@example.com", 1_699_999_996),
            ("bob@example.com", "bob@example.com", 1_699_999_998)]

    def test_old_orders_keep_their_values(self, old):
        """All orders and order lines keep their ids and values."""
        columns = "id, status, subtotal, discount, total, placed_at, cancelled_at, coupon"
        before = support.query(old, f"SELECT {columns} FROM orders ORDER BY id")
        lines = support.query(old, "SELECT * FROM order_lines ORDER BY order_id, sku")
        open_shop(old).db.close()
        assert support.query(old, f"SELECT {columns} FROM orders ORDER BY id") == before
        assert support.query(old, "SELECT order_id, sku, qty, unit_price FROM order_lines ORDER BY order_id, sku") == lines
        assert support.query(old, "PRAGMA foreign_key_check") == []

    def test_column_is_replaced(self, old):
        """It is `NOT NULL` and references `customers(id)`."""
        open_shop(old).db.close()
        columns = {row[1]: row[3] for row in support.query(old, "PRAGMA table_info(orders)")}
        assert columns.get("customer_id") == 1 and "customer_email" not in columns
        assert ("customers", "customer_id") in {(r[2], r[3]) for r in support.query(old, "PRAGMA foreign_key_list(orders)")}

    def test_blank_emails(self, old):
        """raise `SchemaError` with a message that contains the ids of all such orders, and leave the file as it was"""
        conn = sqlite3.connect(old)
        conn.executescript("UPDATE orders SET customer_email = ' ' || char(9) WHERE id = 2;"
                           "UPDATE orders SET customer_email = '' WHERE id = 4;")
        conn.close()
        before = support.state(old)
        with pytest.raises(SchemaError) as error:
            open_shop(old)
        assert "2" in str(error.value) and "4" in str(error.value)
        assert support.state(old) == before

    def test_place_order_finds_the_customer(self, old):
        """`place_order` finds the customer by `email_key` or creates one."""
        shop = open_shop(old, clock=support.Clock())
        ann = orders.get_order(shop, 1)["customer_id"]
        order = orders.place_order(shop, "  ANN@example.com", {"mug": 1})
        assert (order["customer_id"], order["customer_email"]) == (ann, "Ann@Example.com")
        new = orders.place_order(shop, " Cy@Example.com", {"mug": 1})
        assert new["customer_email"] == "Cy@Example.com" and len(customers(old)) == 4

    def test_history(self, old):
        """the customer's orders for any spelling of the email, newest first (highest id first)"""
        shop = open_shop(old, clock=support.Clock())
        newest = orders.place_order(shop, "ann@example.com", {"mug": 1})["id"]
        found = orders.history(shop, " ANN@EXAMPLE.COM ")
        assert [order["id"] for order in found] == [newest, 3, 1]
        assert found[1] == orders.get_order(shop, 3)
        assert [order["id"] for order in orders.history(shop, "STRASSE@example.com")] == [4]
        assert orders.history(shop, "nobody@example.com") == []


class TestContract:
    def test_deleted_ids_are_not_used_again(self, old):
        """Order ids are never reused, also after an order row is deleted."""
        shop = open_shop(old, clock=support.Clock())
        assert orders.place_order(shop, "ann@example.com", {"mug": 1})["id"] == 6

    def test_new_and_old_files_are_equal(self, tmp_path):
        """A new file and a migrated file have the same tables, columns, indexes, and triggers."""
        assert support.upgraded_like_new(tmp_path)

    def test_index_and_trigger_are_kept(self, old):
        """A migration keeps everything that it is not meant to change."""
        open_shop(old).db.close()
        schema = support.schema(old)
        assert "trigger orders_total_is_final" in schema
        assert (0, ("placed_at",)) in schema["orders"][2]

    def test_references_still_work(self, old):
        """A migration keeps everything that it is not meant to change."""
        shop = open_shop(old)
        with pytest.raises(sqlite3.IntegrityError):
            shop.db.execute("INSERT INTO order_lines (order_id, sku, qty, unit_price) VALUES (99, 'mug', 1, 1)")
        shop.db.execute("DELETE FROM orders WHERE id = 1")
        assert support.query(old, "SELECT COUNT(*) FROM order_lines WHERE order_id = 1") == [(0,)]

    @pytest.mark.parametrize("version", [1, 2])
    def test_process_dies_at_any_moment(self, tmp_path, monkeypatch, version):
        """Each migration runs completely or leaves the file as it was, also when the process dies."""
        source, path = str(tmp_path / "source.db"), str(tmp_path / "copy.db")
        support.old_file(source, version)
        allowed = [support.state(source)]
        shutil.copy(source, path)
        if version == 1:
            conn = support.real_connect(path)
            conn.executescript(support.BASE_DB["V2"] + "PRAGMA user_version = 2;")
            conn.close()
            allowed.append(support.state(path))
        open_shop(path).db.close()
        allowed.append(support.state(path))
        budget = {}

        def connect(*args, **kwargs):
            conn = support.real_connect(*args, **kwargs)

            def tick():
                budget["left"] -= 1
                return budget["left"] < 0

            conn.set_progress_handler(tick, 25)
            return conn

        monkeypatch.setattr(sqlite3, "connect", connect)
        for steps in range(0, 5000):
            path = str(tmp_path / f"copy-{steps}.db")
            shutil.copy(source, path)
            budget["left"] = steps
            try:
                open_shop(path).db.close()
            except Exception:  # noqa: BLE001 - only the file matters
                assert support.state(path) in allowed, f"half a migration after {steps} steps"
            else:
                break
        assert steps > 5 and support.state(path) == allowed[-1]

    @pytest.mark.parametrize("version", [0, 1, 2])
    def test_many_processes_open_the_file(self, tmp_path, monkeypatch, version):
        """Several processes may open an old or a new file at the same moment. All of them must succeed."""
        path = str(tmp_path / "shared.db")
        if version:
            support.old_file(path, version)
        support.slow_sql(monkeypatch, 0.001)
        results = support.parallel(path, [lambda s: s.db.one("SELECT COUNT(*) FROM customers")[0]] * 6)
        assert results == [3 if version else 0] * 6

    def test_newer_file(self, tmp_path):
        """A file with a higher version than the code knows is refused with `SchemaError` and not changed."""
        path = tmp_path / "newer.db"
        open_shop(str(path)).db.close()
        conn = sqlite3.connect(path)
        conn.execute("PRAGMA user_version = 99")
        conn.close()
        before = path.read_bytes()
        with pytest.raises(SchemaError):
            open_shop(str(path))
        assert path.read_bytes() == before
