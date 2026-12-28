"""Daily report. Each docstring quotes the sentence that the test checks."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
import support
from shop import open_shop, orders, reports

BERLIN = "Europe/Berlin"


def moment(text, timezone=BERLIN):
    return int(datetime.fromisoformat(text).replace(tzinfo=ZoneInfo(timezone)).timestamp())


@pytest.fixture
def path(tmp_path):
    return str(tmp_path / "shop.db")


@pytest.fixture
def shop(path):
    return support.new_shop(path, timezone=BERLIN)


def place(shop, text, lines=None):
    shop.clock.now = moment(text)
    return orders.place_order(shop, "ann@example.com", lines or {"mug": 1})["id"]


def cancel(shop, text, order_id):
    shop.clock.now = moment(text)
    orders.cancel_order(shop, order_id)


def fresh(path, day, timezone=BERLIN):
    """The report of a shop that has never cached anything: the orders are copied, the cache is not."""
    start, end = (moment(f"{d.isoformat()}T00:00", timezone) for d in (day, date.fromordinal(day.toordinal() + 1)))
    count, gross = support.query(
        path, "SELECT COUNT(*), COALESCE(SUM(total), 0) FROM orders WHERE placed_at >= ? AND placed_at < ?", start, end)[0]
    units = support.query(path, "SELECT COALESCE(SUM(qty), 0) FROM order_lines JOIN orders ON id = order_id "
                                "WHERE placed_at >= ? AND placed_at < ?", start, end)[0][0]
    cancelled = support.query(path, "SELECT COALESCE(SUM(total), 0) FROM orders WHERE cancelled_at >= ? AND cancelled_at < ?",
                              start, end)[0][0]
    return {"orders": count, "units": units, "gross": gross, "cancelled": cancelled, "net": gross - cancelled}


class TestTask:
    def test_spring_day(self, shop, path):
        """the report of 2026-03-29, the day our clocks changed, contains an order of the next day"""
        place(shop, "2026-03-29T23:30")
        place(shop, "2026-03-30T00:30")
        assert [reports.daily(shop, date(2026, 3, d))["orders"] for d in (29, 30)] == [1, 1]

    def test_autumn_day(self, shop, path):
        """They say that other days are wrong, too"""
        place(shop, "2026-10-25T23:30")
        assert [reports.daily(shop, date(2026, 10, d))["orders"] for d in (25, 26)] == [1, 0]

    def test_order_with_several_products(self, shop, path):
        """an order with several products is counted more than once in `gross`"""
        place(shop, "2026-05-29T12:00", {"mug": 2, "tee": 1, "pin": 3})
        day = date(2026, 5, 29)
        assert reports.daily(shop, day) == fresh(path, day)
        assert reports.daily(shop, day)["units"] == 6

    def test_order_after_the_report(self, shop, path):
        """some reports only become right after we delete the cache by hand"""
        day = date(2026, 5, 29)
        for text in ("2026-05-29T00:30", "2026-05-29T12:00", "2026-05-29T23:59"):
            reports.daily(shop, day)
            place(shop, text)
            assert reports.daily(shop, day) == fresh(path, day)

    def test_cancellation_after_the_report(self, shop, path):
        """some reports only become right after we delete the cache by hand"""
        order_id = place(shop, "2026-05-20T12:00")
        placed_on, cancelled_on = date(2026, 5, 20), date(2026, 5, 29)
        for day in (placed_on, cancelled_on):
            reports.daily(shop, day)
        cancel(shop, "2026-05-29T01:00", order_id)
        assert reports.daily(shop, placed_on)["net"] == 1200
        assert reports.daily(shop, cancelled_on) == {"orders": 0, "units": 0, "gross": 0, "cancelled": 1200, "net": -1200}

    def test_old_cached_reports(self, path):
        """After the update nobody may see them again."""
        support.old_file(path)
        conn = support.real_connect(path)
        for day in ("2023-11-14", "2026-05-29"):
            conn.execute("INSERT INTO report_cache VALUES (?, ?)", (day, '{"orders": 77}'))
        conn.commit()
        conn.close()
        shop = open_shop(path, clock=support.Clock(), timezone=BERLIN)
        for day in (date(2023, 11, 14), date(2026, 5, 29)):
            assert reports.daily(shop, day) == fresh(path, day)


class TestContract:
    def test_midnight_belongs_to_one_day(self, shop, path):
        """Each moment belongs to exactly one report day."""
        order_id = place(shop, "2026-05-29T00:00")
        cancel(shop, "2026-05-30T00:00", order_id)
        found = [reports.daily(shop, date(2026, 5, d)) for d in (28, 29, 30)]
        assert [r["orders"] for r in found] == [0, 1, 0] and [r["cancelled"] for r in found] == [0, 0, 1200]

    def test_other_time_zone(self, shop, path):
        """also after the shop's time zone setting changes"""
        place(shop, "2026-05-29T03:00")
        day = date(2026, 5, 29)
        assert reports.daily(shop, day)["orders"] == 1
        other = open_shop(path, clock=support.Clock(), timezone="America/New_York")
        assert reports.daily(other, day)["orders"] == 0
        assert reports.daily(shop, day)["orders"] == 1

    def test_change_after_another_time_zone(self, shop, path):
        """A cached report must equal a fresh one at any time"""
        zones = {zone: open_shop(path, clock=support.Clock(), timezone=zone) for zone in (BERLIN, "Asia/Tokyo")}
        days = [date(2026, 5, d) for d in (28, 29, 30)]
        for writer in zones.values():
            for text in ("2026-05-29T01:00", "2026-05-29T18:00"):
                for reader in zones.values():
                    for day in days:
                        reports.daily(reader, day)
                place(writer, text)
                for zone, reader in zones.items():
                    assert [reports.daily(reader, day) for day in days] == [fresh(path, day, zone) for day in days]

    def test_production_file(self, tmp_path):
        """A new file and a migrated file have the same tables, columns, indexes, and triggers."""
        assert support.upgraded_like_new(tmp_path)

    def test_repeated_report(self, shop, path):
        """Reports are cached."""
        day = date(2026, 5, 29)
        place(shop, "2026-05-29T12:00")
        before = support.state(path)
        first = reports.daily(shop, day)
        stored = support.state(path)
        assert stored != before
        assert reports.daily(shop, day) == first and support.state(path) == stored
