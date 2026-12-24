"""Event delivery. Each docstring quotes the sentence that the test checks."""

import threading

import pytest
import support
from shop import open_shop, outbox


@pytest.fixture
def path(tmp_path):
    return str(tmp_path / "shop.db")


@pytest.fixture
def shop(path):
    return support.open_shop(path, clock=support.Clock())


def add(shop, *order_ids):
    with shop.db.transaction():
        for order_id in order_ids:
            outbox.add(shop, order_id, "e", {"n": order_id}, shop.clock())


def fail(event):
    raise RuntimeError(f"no luck with {event['id']}")


def ids(events):
    return [event["id"] for event in events]


class TestTask:
    def test_delivers_in_order(self, shop, path):
        """Call `handler(event)` with the shape of `event_view` for events that are due"""
        add(shop, 1, 2, 1)
        got = []
        assert outbox.dispatch(shop, got.append) == 3
        assert got[0] == {"id": 1, "order_id": 1, "name": "e", "payload": {"n": 1}}
        assert sorted(ids(got)) == [1, 2, 3] and ids(got).index(1) < ids(got).index(3)
        assert support.query(path, "SELECT COUNT(*) FROM outbox WHERE delivered_at = ?", support.NOON) == [(3,)]
        assert outbox.dispatch(shop, got.append) == 0 and outbox.pending(shop) == []

    def test_limit_counts_handler_calls(self, shop):
        """at most `limit` handler calls"""
        add(shop, 1, 2, 3, 4)
        calls = []

        def handler(event):
            calls.append(event["id"])
            if len(calls) == 1:
                raise RuntimeError

        assert outbox.dispatch(shop, handler, limit=3) == 2 and len(calls) == 3

    def test_failure_blocks_only_its_order(self, shop):
        """While an earlier event of the same order is neither delivered nor dead, a later one is not handed out."""
        add(shop, 1, 1, 2, 2)
        got = []

        def handler(event):
            if event["id"] == 1:
                raise RuntimeError
            got.append(event["id"])

        assert outbox.dispatch(shop, handler) == 2
        assert got == [3, 4]
        assert ids(outbox.pending(shop)) == [1, 2]

    def test_retry_times_and_death(self, shop):
        """at the earliest 10 seconds after the first failure, 20 after the second, 40 after the third, and 80 after the fourth"""
        add(shop, 1, 1)
        calls = []

        def handler(event):
            calls.append(event["id"])
            if event["id"] == 1:
                fail(event)

        for number, wait in enumerate((10, 20, 40, 80), start=1):
            assert outbox.dispatch(shop, handler) == 0 and calls == [1] * number
            shop.clock.now += wait - 1
            assert outbox.dispatch(shop, handler) == 0 and calls == [1] * number
            shop.clock.now += 1
        assert outbox.dispatch(shop, handler) == 1
        assert calls == [1] * 5 + [2]
        shop.clock.now += 10_000
        assert outbox.dispatch(shop, handler) == 0 and outbox.pending(shop) == []

    def test_dead_events(self, shop):
        """the dead events, oldest first, in the shape of `event_view` plus `"error"` with the text of the last exception"""
        add(shop, 1, 2)
        for _ in range(5):
            outbox.dispatch(shop, fail)
            shop.clock.now += 100
        assert outbox.dead(shop) == [
            {"id": n, "order_id": n, "name": "e", "payload": {"n": n}, "error": f"no luck with {n}"} for n in (1, 2)]

    def test_other_worker_during_the_handler(self, shop, path):
        """While a worker handles an event, no other worker gets it."""
        add(shop, 1, 1, 2)
        other = open_shop(path, clock=shop.clock)
        seen = []

        def handler(event):
            if event["id"] == 1:
                assert outbox.dispatch(other, lambda e: seen.append(e["id"])) == 1

        assert outbox.dispatch(shop, handler) == 2 and seen == [3]

    def test_worker_dies(self, shop, path):
        """the event is free again 60 seconds after it was handed out, and this does not count as a failure"""
        add(shop, 1)

        def die(event):
            raise support.Die

        other = open_shop(path, clock=shop.clock)
        got = []
        for _ in range(6):
            with pytest.raises(support.Die):
                outbox.dispatch(shop, die)
            shop.clock.now += 59
            assert outbox.dispatch(other, got.append) == 0 and got == []
            shop.clock.now += 1
        assert outbox.dead(shop) == []
        with pytest.raises(support.Die):
            outbox.dispatch(shop, die)
        shop.clock.now += 60
        assert outbox.dispatch(other, fail) == 0
        shop.clock.now += 10
        assert outbox.dispatch(other, got.append) == 1

    @pytest.mark.parametrize("slow_fails", [True, False])
    def test_slow_worker(self, shop, path, slow_fails):
        """When a worker needs longer than that and another worker has got the event, the result of the slow worker is ignored."""
        add(shop, 1)
        other = open_shop(path, clock=shop.clock)

        def slow(event):
            shop.clock.now += 61
            assert outbox.dispatch(other, fail) == 0
            if slow_fails:
                raise RuntimeError("slow")

        assert outbox.dispatch(shop, slow) == 0
        assert ids(outbox.pending(shop)) == [1]
        shop.clock.now += 9
        assert outbox.dispatch(shop, fail) == 0 and outbox.dead(shop) == []
        shop.clock.now += 1
        assert outbox.dispatch(shop, lambda event: None) == 1

    def test_slow_worker_after_delivery(self, shop, path):
        """the result of the slow worker is ignored"""
        add(shop, 1)
        other = open_shop(path, clock=shop.clock)

        def slow(event):
            shop.clock.now += 61
            assert outbox.dispatch(other, lambda e: None) == 1
            shop.clock.now += 5
            raise RuntimeError("slow")

        assert outbox.dispatch(shop, slow) == 0
        assert support.query(path, "SELECT delivered_at FROM outbox") == [(support.NOON + 61,)]
        shop.clock.now += 1_000
        assert outbox.pending(shop) == [] and outbox.dispatch(shop, fail) == 0

    def test_many_workers(self, shop, path, monkeypatch):
        """Several worker processes call it at the same time."""
        add(shop, *[order_id for _ in range(4) for order_id in range(1, 7)])
        support.slow_sql(monkeypatch, 0.001)
        got, lock = [], threading.Lock()

        def handler(event):
            with lock:
                got.append(event)

        results = support.parallel(path, [lambda s: outbox.dispatch(s, handler)] * 4, clock=support.Clock())
        assert all(isinstance(result, int) for result in results), results
        assert sum(results) == 24 and sorted(ids(got)) == list(range(1, 25))
        for order_id in range(1, 7):
            own = [event["id"] for event in got if event["order_id"] == order_id]
            assert own == sorted(own)


class TestContract:
    def test_no_lock_during_the_handler(self, shop, path):
        """Never wait for something slow (the payment gateway, a file, a handler) inside a transaction"""
        add(shop, 1, 2)
        free = []
        outbox.dispatch(shop, lambda event: free.append(support.can_write(path)))
        assert free == [True, True]

    def test_production_file(self, tmp_path):
        """Opening a file runs the missing migrations."""
        assert support.upgraded_like_new(tmp_path)
        shop = open_shop(str(tmp_path / "upgraded.db"), clock=support.Clock())
        assert outbox.dispatch(shop, lambda event: None) == 5
