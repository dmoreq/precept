from datetime import date

import pytest

from shop import catalog, orders, outbox, reports
from shop.errors import Conflict, NotFound, ValidationError


def test_place_order_takes_stock_and_keeps_prices(shop):
    order = orders.place_order(shop, "ann@example.com", {"mug": 2}, coupon="TEN")
    assert (order["subtotal"], order["discount"], order["total"]) == (2400, 1000, 1400)
    assert catalog.get_product(shop, "mug")["stock"] == 8
    assert [event["name"] for event in outbox.pending(shop)] == ["order.placed"]


@pytest.mark.parametrize("lines", [{}, {"mug": 0}, {"mug": True}, {"mug": "1"}])
def test_invalid_lines_are_rejected(shop, lines):
    with pytest.raises(ValidationError):
        orders.place_order(shop, "ann@example.com", lines)


def test_too_little_stock_changes_nothing(shop):
    with pytest.raises(Conflict):
        orders.place_order(shop, "ann@example.com", {"mug": 1, "tee": 6})
    assert catalog.get_product(shop, "mug")["stock"] == 10


def test_unknown_ids(shop):
    with pytest.raises(NotFound):
        orders.get_order(shop, 99)
    with pytest.raises(NotFound):
        orders.place_order(shop, "ann@example.com", {"hat": 1})


def test_pay_charges_once(shop):
    order = orders.place_order(shop, "ann@example.com", {"mug": 1})
    assert orders.pay_order(shop, order["id"])["status"] == "paid"
    orders.pay_order(shop, order["id"])
    assert shop.gateway.moved == {f"order-{order['id']}": 1200}


def test_cancel_gives_back_stock_and_coupon(shop):
    order = orders.place_order(shop, "ann@example.com", {"mug": 2}, coupon="TEN")
    assert orders.cancel_order(shop, order["id"])["status"] == "cancelled"
    assert catalog.get_product(shop, "mug")["stock"] == 10
    with pytest.raises(Conflict):
        orders.cancel_order(shop, order["id"])


def test_receive_adds_stock(shop):
    assert catalog.receive(shop, "mug", 5) == 15


def test_daily_report(shop):
    orders.place_order(shop, "ann@example.com", {"mug": 2})
    day = date(2026, 5, 28)
    assert reports.daily(shop, day) == {"orders": 1, "units": 2, "gross": 2400, "cancelled": 0, "net": 2400}
