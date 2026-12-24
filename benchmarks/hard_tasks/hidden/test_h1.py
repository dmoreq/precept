"""Partial refunds. Each docstring quotes the sentence that the test checks."""

import itertools
import json
from fractions import Fraction

import pytest
import support
from shop import catalog, open_shop, orders, refunds
from shop.errors import Conflict, NotFound, ValidationError
from shop.gateway import Declined, GatewayTimeout


@pytest.fixture
def path(tmp_path):
    return str(tmp_path / "shop.db")


@pytest.fixture
def shop(path):
    return support.new_shop(path, gateway=support.Gateway(path))


def stock(shop, sku):
    return catalog.get_product(shop, sku)["stock"]


def refund_events(path):
    return [json.loads(row[0]) for row in support.query(path, "SELECT payload FROM outbox WHERE name = 'order.refunded'")]


class TestTask:
    def test_result_and_gateway_call(self, shop):
        """Return `{"order_id": ..., "request_id": ..., "amount": <cents>, "status": "done"}`."""
        order_id = support.paid_order(shop, {"mug": 2, "tee": 1})
        result = refunds.refund(shop, order_id, {"mug": 1}, "r1")
        assert result == {"order_id": order_id, "request_id": "r1", "amount": 1200, "status": "done"}
        assert shop.gateway.refunded() == 1200

    def test_unpaid_order(self, shop):
        """An order that is not paid, a sku that is not in the order, or more units than are left to refund: `Conflict`."""
        order_id = orders.place_order(shop, "ann@example.com", {"mug": 1})["id"]
        with pytest.raises(Conflict):
            refunds.refund(shop, order_id, {"mug": 1}, "r1")

    def test_too_many_units(self, shop):
        """An order that is not paid, a sku that is not in the order, or more units than are left to refund: `Conflict`."""
        order_id = support.paid_order(shop, {"mug": 3, "tee": 1})
        refunds.refund(shop, order_id, {"mug": 2}, "r1")
        for lines in ({"mug": 2}, {"pin": 1}, {"tee": 1, "mug": 2}):
            with pytest.raises(Conflict):
                refunds.refund(shop, order_id, lines, "r2")
        assert shop.gateway.refunded() == 2400

    def test_share_of_the_discount(self, shop):
        """the total paid back for the order differs by less than one cent from the exact share"""
        units = [{"pin": 1}] * 7 + [{"mug": 1}] * 2 + [{"tee": 1}]
        price = {"pin": 333, "mug": 1200, "tee": 2500}
        for number, order_of_units in enumerate((units, units[::-1], units[5:] + units[:5])):
            order_id = support.paid_order(shop, {"pin": 7, "mug": 2, "tee": 1}, coupon="TEN")
            order = orders.get_order(shop, order_id)
            returned = paid = 0
            for step, lines in enumerate(order_of_units):
                paid += refunds.refund(shop, order_id, lines, f"r{number}-{step}")["amount"]
                returned += price[next(iter(lines))]
                assert abs(paid - Fraction(order["total"] * returned, order["subtotal"])) < 1
            assert paid == order["total"]

    def test_free_order(self, shop):
        """After the last unit it equals the order total."""
        order_id = support.paid_order(shop, {"mug": 2}, coupon="FREE")
        assert refunds.refund(shop, order_id, {"mug": 2}, "r1")["amount"] == 0
        assert stock(shop, "mug") == 100

    def test_stock(self, shop):
        """Refunded units go back into the stock when the refund is done."""
        order_id = support.paid_order(shop, {"mug": 3})
        refunds.refund(shop, order_id, {"mug": 2}, "r1")
        assert stock(shop, "mug") == 99

    def test_repeated_request(self, shop, path):
        """A repeated call with the same `request_id`, order, and lines returns the first result and changes nothing."""
        order_id = support.paid_order(shop, {"mug": 2, "tee": 2})
        first = refunds.refund(shop, order_id, {"mug": 1, "tee": 1}, "r1")
        before = support.state(path)
        assert refunds.refund(shop, order_id, {"tee": 1, "mug": 1}, "r1") == first
        assert support.state(path) == before

    def test_request_id_of_another_refund(self, shop):
        """The same `request_id` with another order or other lines: `Conflict`."""
        order_id, other_id = support.paid_order(shop, {"mug": 3}), support.paid_order(shop, {"mug": 3})
        refunds.refund(shop, order_id, {"mug": 1}, "r1")
        for target, lines in ((order_id, {"mug": 2}), (other_id, {"mug": 1})):
            with pytest.raises(Conflict):
                refunds.refund(shop, target, lines, "r1")

    def test_declined(self, shop):
        """The units can then be refunded by another request, and the same request can be tried again."""
        order_id = support.paid_order(shop, {"mug": 2})
        shop.gateway.plan = ["declined", "declined"]
        for request in ("r1", "r2"):
            with pytest.raises(Declined):
                refunds.refund(shop, order_id, {"mug": 1}, request)
        assert stock(shop, "mug") == 98
        assert refunds.refund(shop, order_id, {"mug": 1}, "r3")["amount"] == 1200
        assert refunds.refund(shop, order_id, {"mug": 1}, "r1")["amount"] == 1200

    @pytest.mark.parametrize("outcome", ["timeout_moved", "timeout_lost"])
    def test_timeout(self, shop, path, outcome):
        """A repeated call with the same `request_id` finishes it."""
        order_id = support.paid_order(shop, {"mug": 2})
        shop.gateway.plan = [outcome]
        with pytest.raises(GatewayTimeout):
            refunds.refund(shop, order_id, {"mug": 2}, "r1")
        assert stock(shop, "mug") == 98 and refund_events(path) == []
        with pytest.raises(Conflict):
            refunds.refund(shop, order_id, {"mug": 1}, "r2")
        assert refunds.refund(shop, order_id, {"mug": 2}, "r1")["status"] == "done"
        assert shop.gateway.refunded() == 2400 and stock(shop, "mug") == 100

    def test_process_dies(self, shop, path):
        """The same holds when the process died during the gateway call."""
        order_id = support.paid_order(shop, {"mug": 2})
        shop.gateway.plan = ["die"]
        with pytest.raises(support.Die):
            refunds.refund(shop, order_id, {"mug": 1}, "r1")
        shop.db.close()
        again = open_shop(path, gateway=shop.gateway, clock=support.Clock())
        with pytest.raises(Conflict):
            refunds.refund(again, order_id, {"mug": 2}, "r2")
        assert refunds.refund(again, order_id, {"mug": 1}, "r1")["amount"] == 1200
        assert again.gateway.refunded() == 1200

    def test_event(self, shop, path):
        """A finished refund adds the event `order.refunded` with the payload"""
        order_id = support.paid_order(shop, {"mug": 2})
        refunds.refund(shop, order_id, {"mug": 2}, "r1")
        assert refund_events(path) == [{"order_id": order_id, "request_id": "r1", "amount": 2400}]
        assert orders.get_order(shop, order_id)["status"] == "paid"


class TestContract:
    @pytest.mark.parametrize("lines", [{"mug": 0}, {"mug": True}, {"mug": "1"}, {"mug": -1}])
    def test_invalid_lines(self, shop, path, lines):
        """Counts and quantities are real integers"""
        order_id = support.paid_order(shop, {"mug": 1})
        before = support.state(path)
        with pytest.raises(ValidationError):
            refunds.refund(shop, order_id, lines, "r1")
        assert support.state(path) == before

    def test_unknown_order(self, shop):
        """an unknown id raises `NotFound`"""
        with pytest.raises(NotFound):
            refunds.refund(shop, 999, {"mug": 1}, "r1")

    def test_audit(self, shop, path):
        """Each business change writes one `audit` row in the same transaction."""
        order_id = support.paid_order(shop, {"mug": 2})
        before = support.query(path, "SELECT COUNT(*) FROM audit")[0][0]
        refunds.refund(shop, order_id, {"mug": 1}, "r1", actor="eve")
        rows = support.query(path, "SELECT actor FROM audit ORDER BY id")
        assert len(rows) > before and set(rows[before:]) == {("eve",)}

    def test_no_lock_during_the_gateway_call(self, shop):
        """Never wait for something slow (the payment gateway, a file, a handler) inside a transaction"""
        refunds.refund(shop, support.paid_order(shop, {"mug": 1}), {"mug": 1}, "r1")
        assert not shop.gateway.blocked

    def test_same_unit_at_the_same_time(self, shop, path, monkeypatch):
        """A decision must not depend on a value that another process can change before the write."""
        order_ids = [support.paid_order(shop, {"mug": 1}) for _ in range(4)]
        support.slow_sql(monkeypatch)
        for order_id in order_ids:
            actions = [lambda s, n=n, o=order_id: refunds.refund(s, o, {"mug": 1}, f"r{o}-{n}") for n in range(4)]
            results = support.parallel(path, actions, gateway=shop.gateway, clock=support.Clock())
            assert sum(isinstance(result, dict) for result in results) == 1, results
        assert shop.gateway.refunded() == 1200 * len(order_ids)

    def test_distinct_keys(self, shop):
        """A repeated key returns the first result and moves no money again."""
        for order_id, request in itertools.product([support.paid_order(shop, {"mug": 9}) for _ in range(2)], "ab"):
            refunds.refund(shop, order_id, {"mug": 1}, f"{request}{order_id}")
        assert shop.gateway.refunded() == 4800

    def test_production_file(self, tmp_path):
        """A new file and a migrated file have the same tables, columns, indexes, and triggers."""
        assert support.upgraded_like_new(tmp_path)
        path = str(tmp_path / "upgraded.db")
        shop = open_shop(path, gateway=support.Gateway(path), clock=support.Clock())
        orders.pay_order(shop, 1)
        assert refunds.refund(shop, 1, {"mug": 2, "tee": 1}, "r1")["amount"] == 4900
