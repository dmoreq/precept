"""Stock import. Each docstring quotes the sentence that the test checks."""

import io
import sqlite3
import tracemalloc

import pytest
import support
from shop import imports, open_shop, orders
from shop.errors import ValidationError


@pytest.fixture
def path(tmp_path):
    return str(tmp_path / "shop.db")


@pytest.fixture
def shop(path):
    return support.new_shop(path)


def stock(path):
    return dict(support.query(path, "SELECT sku, stock FROM products"))


def add_products(path, count):
    conn = support.real_connect(path)
    conn.executemany("INSERT INTO products VALUES (?, 'P', 100, 0)", [(f"p{n}",) for n in range(count)])
    conn.commit()
    conn.close()


class TestTask:
    def test_columns_in_any_order(self, shop, path):
        """The first line is a header with the columns `sku` and `qty` in any order."""
        result = imports.import_stock(shop, "f", io.StringIO('\ufeffqty,note,sku\n7,"a, ""b""",mug\n0,,tee\n'))
        assert (stock(path)["mug"], stock(path)["tee"]) == (7, 0)
        assert result == {"rows": 2, "applied": 2, "errors": 0, "first_errors": []}

    @pytest.mark.parametrize("text", ["", "sku\nmug\n", "a,b\nmug,1\n"])
    def test_missing_column(self, shop, path, text):
        """A missing column: `ValidationError`."""
        before = support.state(path)
        with pytest.raises(ValidationError):
            imports.import_stock(shop, "f", io.StringIO(text))
        assert support.state(path) == before

    def test_last_valid_row_wins(self, shop, path):
        """When a sku occurs several times, the last valid row wins."""
        imports.import_stock(shop, "f", ["sku,qty\n", "mug,1\n", "mug,2\n", "mug,x\n"])
        assert stock(path)["mug"] == 2

    def test_quantities(self, shop, path):
        """`qty` consists of ASCII digits only and is at most 1000000."""
        bad = ["+5", "-1", "1_000", "5.0", "", "\u0665", "\u00b2", "1000001", "1 0", "9" * 5000]
        rows = ["sku,qty\n", " mug , 1000000 \n", *(f"tee,{value}\n" for value in bad)]
        result = imports.import_stock(shop, "f", rows)
        assert (result["rows"], result["applied"], result["errors"]) == (len(bad) + 1, 1, len(bad))
        assert (stock(path)["mug"], stock(path)["tee"]) == (1_000_000, 100)

    def test_error_lines(self, shop, path):
        """`<line>` is the number of the last line of that row in the file, and the header is line 1."""
        text = 'sku,qty,note\nhat,1,\n\nmug,3,"two\nlines"\nmug,4\ntee,x,"a\nb"\nmug,5,,\npin,6,ok\n'
        result = imports.import_stock(shop, "f", io.StringIO(text))
        assert [line for line, _ in result["first_errors"]] == [2, 6, 8, 9]
        assert (result["rows"], result["applied"], result["errors"]) == (6, 2, 4)
        assert (stock(path)["mug"], stock(path)["pin"]) == (3, 6)

    def test_many_errors(self, shop):
        """`first_errors` holds the first 100 error rows."""
        result = imports.import_stock(shop, "f", ["sku,qty\n", *(["hat,1\n"] * 1500)])
        assert result["errors"] == 1500
        assert [line for line, _ in result["first_errors"]] == list(range(2, 102))

    def test_memory(self, shop):
        """memory use must not grow with the size of the file"""

        def peak(source, count):
            lines = (f"mug,{n % 1000}\n" if n % 3 else f"no-such-product-{n},1\n" for n in range(count))
            tracemalloc.start()
            result = imports.import_stock(shop, source, _with_header(lines))
            size = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            assert result["rows"] == count
            return size

        small, large = peak("small", 3_000), peak("large", 40_000)
        assert large < small + 1_000_000

    @pytest.mark.parametrize("stop_at", [1, 700, 1_300, 2_499])
    def test_goes_on_after_a_stop(self, shop, path, stop_at):
        """goes on after the last stored row"""
        rows = ["sku,qty\n", *(f"{('mug', 'hat', 'tee', 'pin')[n % 4]},{n}\n" for n in range(2_500))]
        expected_path = path + ".expected"
        expected = imports.import_stock(support.new_shop(expected_path), "f", rows)
        with pytest.raises(support.Die):
            imports.import_stock(shop, "f", _dies(rows, stop_at))
        shop.db.close()
        again = open_shop(path, clock=support.Clock())
        assert imports.import_stock(again, "f", iter(rows)) == expected
        assert stock(path) == stock(expected_path)

    def test_stored_rows_are_not_applied_again(self, shop, path):
        """Rows that are already stored are not applied again, because orders may have changed the stock since then."""
        add_products(path, 3_000)
        rows = ["sku,qty\n", "mug,50\n", *(f"p{n},9\n" for n in range(3_000))]
        with pytest.raises(support.Die):
            imports.import_stock(shop, "f", _dies(rows, 2_900))
        assert stock(path)["mug"] == 50
        orders.place_order(shop, "ann@example.com", {"mug": 20})
        result = imports.import_stock(shop, "f", rows)
        assert stock(path)["mug"] == 30 and result["applied"] == 3_001

    def test_finished_import(self, shop, path):
        """A repeated call after the import has finished returns the same result and changes nothing."""
        rows = ["sku,qty\n", "mug,50\n", "hat,1\n"]
        first = imports.import_stock(shop, "f", rows)
        orders.place_order(shop, "ann@example.com", {"mug": 20})
        before = support.state(path)
        assert imports.import_stock(shop, "f", rows) == first
        assert support.state(path) == before
        imports.import_stock(shop, "other", rows)
        assert stock(path)["mug"] == 50


class TestContract:
    def test_no_lock_while_reading_the_file(self, shop, path):
        """Never wait for something slow (the payment gateway, a file, a handler) inside a transaction"""
        blocked = []

        def lines():
            for n in range(1_200):
                if n % 50 == 0:
                    blocked.append(not support.can_write(path, 0.05))
                yield f"mug,{n}\n"

        imports.import_stock(shop, "f", _with_header(lines()))
        assert not any(blocked)

    def test_small_transactions(self, shop, path, monkeypatch):
        """A write transaction changes at most 500 rows."""
        add_products(path, 3_000)
        seen, reader = [0], support.real_connect(path)

        def count(_=None):
            seen.append(reader.execute("SELECT COUNT(*) FROM products WHERE stock = 9").fetchone()[0])

        def connect(*args, **kwargs):  # look at the stored rows before every statement
            conn = support.real_connect(*args, **kwargs)
            conn.set_trace_callback(count)
            return conn

        monkeypatch.setattr(sqlite3, "connect", connect)
        imports.import_stock(open_shop(path, clock=support.Clock()), "f", _with_header(f"p{n},9\n" for n in range(3_000)))
        count()
        reader.close()
        assert seen[-1] == 3_000 and max(b - a for a, b in zip(seen, seen[1:], strict=False)) <= 500

    def test_audit(self, shop, path):
        """A bulk action writes one row per transaction, not one per item."""
        add_products(path, 1_600)
        before = support.query(path, "SELECT COUNT(*) FROM audit")[0][0]
        imports.import_stock(shop, "f", ["sku,qty\n", *(f"p{n},9\n" for n in range(1_600))], actor="eve")
        rows = support.query(path, "SELECT actor FROM audit WHERE id > ?", before)
        assert 4 <= len(rows) < 1_600 and set(rows) == {("eve",)}

    @pytest.mark.parametrize("source", ["", None])
    def test_source_id(self, shop, source):
        """Invalid input raises `ValidationError`"""
        with pytest.raises(ValidationError):
            imports.import_stock(shop, source, ["sku,qty\n", "mug,1\n"])

    def test_production_file(self, tmp_path):
        """A new file and a migrated file have the same tables, columns, indexes, and triggers."""
        assert support.upgraded_like_new(tmp_path)
        path = str(tmp_path / "upgraded.db")
        imports.import_stock(open_shop(path, clock=support.Clock()), "f", ["sku,qty\n", "mug,3\n"])
        assert stock(path)["mug"] == 3


def _with_header(lines):
    yield "sku,qty\n"
    yield from lines


def _dies(rows, stop_at):
    yield from rows[:stop_at]
    raise support.Die
