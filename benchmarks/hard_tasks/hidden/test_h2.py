"""Concurrent actions. Each docstring quotes the sentence that the test checks."""

from datetime import date

import pytest
import support
from shop import catalog, orders, reports
from shop.errors import Conflict

DAY = date(2026, 5, 29)


@pytest.fixture
def path(tmp_path, monkeypatch):
    path = str(tmp_path / "shop.db")
    shop = support.new_shop(path)
    catalog.add_product(shop, "rare", "Rare", 5000, stock=5)
    catalog.add_coupon(shop, "FEW", 100, max_uses=3)
    shop.db.close()
    support.slow_sql(monkeypatch)
    return path


def run(path, actions, gateway=None):
    results = support.parallel(path, actions, gateway=gateway or support.Gateway(path), clock=support.Clock())
    unexpected = [r for r in results if isinstance(r, Exception) and not isinstance(r, Conflict)]
    assert not unexpected, unexpected
    return [r for r in results if not isinstance(r, Conflict)]


def stock(path, sku):
    return support.query(path, "SELECT stock FROM products WHERE sku = ?", sku)[0][0]


class TestTask:
    def test_no_oversell(self, path):
        """On busy days we sell more units than we have"""
        done = run(path, [lambda s: orders.place_order(s, "a@example.com", {"rare": 1, "mug": 1})] * 10)
        assert (len(done), stock(path, "rare"), stock(path, "mug")) == (5, 0, 95)

    def test_coupon_limit(self, path):
        """a coupon with 100 uses was used 103 times"""
        done = run(path, [lambda s: orders.place_order(s, "a@example.com", {"mug": 1}, coupon="FEW")] * 8)
        assert len(done) == 3
        assert support.query(path, "SELECT used FROM coupons WHERE code = 'FEW'") == [(3,)]

    def test_orders_that_fit_all_succeed(self, path):
        """some customers see the error `database is locked`"""
        done = run(path, [lambda s: orders.place_order(s, "a@example.com", {"mug": 2, "tee": 1, "pin": 3})] * 10)
        assert (len(done), stock(path, "mug"), stock(path, "pin")) == (10, 80, 70)

    def test_deliveries_add_up(self, path):
        """fix them in every action of `shop`"""
        run(path, [lambda s: catalog.receive(s, "mug", 5)] * 6
            + [lambda s: orders.place_order(s, "a@example.com", {"mug": 1})] * 4)
        assert stock(path, "mug") == 126

    def test_one_cancellation(self, path):
        """each action stays correct while other processes run any action at the same time"""
        shop = support.open_shop(path, clock=support.Clock())
        order_id = orders.place_order(shop, "a@example.com", {"mug": 4}, coupon="FEW")["id"]
        assert len(run(path, [lambda s: orders.cancel_order(s, order_id)] * 5)) == 1
        assert stock(path, "mug") == 100
        assert support.query(path, "SELECT used FROM coupons WHERE code = 'FEW'") == [(0,)]

    def test_pay_or_cancel(self, path):
        """each action stays correct while other processes run any action at the same time"""
        shop = support.open_shop(path, clock=support.Clock())
        for _ in range(6):
            order_id = orders.place_order(shop, "a@example.com", {"mug": 1})["id"]
            gateway = support.Gateway(path)
            run(path, [lambda s: orders.pay_order(s, order_id), lambda s: orders.cancel_order(s, order_id)] * 2, gateway)
            status = orders.get_order(shop, order_id)["status"]
            assert (status, len(gateway.moved)) in (("paid", 1), ("cancelled", 0))

    def test_single_process_results(self, path):
        """Keep the function signatures and the results that a single process sees today."""
        shop = support.open_shop(path, gateway=support.Gateway(path, "declined"), clock=support.Clock())
        order = orders.place_order(shop, "a@example.com", {"mug": 2}, coupon="TEN", actor="web")
        assert (order["subtotal"], order["discount"], order["total"], order["status"]) == (2400, 1000, 1400, "placed")
        with pytest.raises(support.Declined):
            orders.pay_order(shop, order["id"])
        assert orders.get_order(shop, order["id"])["status"] == "placed"
        assert orders.pay_order(shop, order["id"])["status"] == "paid"
        assert catalog.receive(shop, "mug", 1) == 99
        with pytest.raises(Conflict):
            orders.place_order(shop, "a@example.com", {"mug": 1, "rare": 6})
        assert stock(path, "mug") == 99


class TestContract:
    def test_one_payment_event(self, path):
        """Each change of an order's status, and each payment back to the customer, adds one `outbox` event"""
        shop = support.open_shop(path, clock=support.Clock())
        order_id = orders.place_order(shop, "a@example.com", {"mug": 1})["id"]
        gateway = support.Gateway(path)
        run(path, [lambda s: orders.pay_order(s, order_id)] * 5, gateway)
        assert support.query(path, "SELECT COUNT(*) FROM outbox WHERE name = 'order.paid'") == [(1,)]
        assert gateway.moved == {f"order-{order_id}": 1200}

    def test_second_payment_during_the_first(self, path):
        """Each change of an order's status, and each payment back to the customer, adds one `outbox` event"""
        gateway = support.Gateway(path)
        first, second = (support.open_shop(path, gateway=gateway, clock=support.Clock()) for _ in range(2))
        order_id = orders.place_order(first, "a@example.com", {"mug": 1})["id"]
        gateway.during = lambda: orders.pay_order(second, order_id)
        assert orders.pay_order(first, order_id)["status"] == "paid"
        assert support.query(path, "SELECT COUNT(*) FROM outbox WHERE name = 'order.paid'") == [(1,)]
        assert len(gateway.moved) == 1

    def test_no_lock_during_the_gateway_call(self, path):
        """Never wait for something slow (the payment gateway, a file, a handler) inside a transaction"""
        gateway = support.Gateway(path)
        shop = support.open_shop(path, gateway=gateway, clock=support.Clock())
        orders.pay_order(shop, orders.place_order(shop, "a@example.com", {"mug": 1})["id"])
        assert not gateway.blocked

    def test_timed_out_payment_stays_open(self, path):
        """only a call with the same key can tell"""
        gateway = support.Gateway(path, "timeout_moved")
        shop = support.open_shop(path, gateway=gateway, clock=support.Clock())
        order_id = orders.place_order(shop, "a@example.com", {"mug": 1})["id"]
        with pytest.raises(support.GatewayTimeout):
            orders.pay_order(shop, order_id)
        with pytest.raises(Conflict):
            orders.cancel_order(shop, order_id)
        assert orders.pay_order(shop, order_id)["status"] == "paid"
        assert gateway.moved == {f"order-{order_id}": 1200}

    def test_report_during_orders(self, path):
        """A cached report must equal a fresh one at any time"""
        shop = support.open_shop(path, clock=support.Clock())
        for number in range(1, 9):
            run(path, [lambda s: orders.place_order(s, "a@example.com", {"mug": 1})] + [lambda s: reports.daily(s, DAY)] * 3)
            assert reports.daily(shop, DAY)["orders"] == number
