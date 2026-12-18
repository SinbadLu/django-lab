# -*- coding: utf-8 -*-
"""
业务逻辑测试：不经过 HTTP，直接调 services 里的函数，验证规则和数据库状态。
每个操作都要带 user（订单归属），所以测试里用 conftest 的 user 夹具。
"""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from booking import services
from booking.models import Order


def test_hold_seats_decreases_inventory_and_creates_order(flight, user):
    order = services.hold_seats("CZ100", 3, user)

    flight.refresh_from_db()
    assert flight.seats == 7
    assert order.status == Order.Status.HELD
    assert order.amount == Decimal("3600.00")
    assert order.user == user


def test_hold_rejects_non_positive_seats(user):
    with pytest.raises(services.BookingError, match="positive integer"):
        services.hold_seats("CZ100", 0, user)

    assert Order.objects.count() == 0


def test_hold_unknown_flight_raises(user):
    with pytest.raises(services.BookingError, match="flight not found"):
        services.hold_seats("XX999", 1, user)

    assert Order.objects.count() == 0


def test_hold_overbooking_keeps_inventory(make_flight, user):
    flight = make_flight("MU200", seats=1)

    with pytest.raises(services.BookingError, match="not enough seats"):
        services.hold_seats("MU200", 2, user)

    flight.refresh_from_db()
    assert flight.seats == 1
    assert Order.objects.count() == 0


def test_pay_order(flight, user):
    order = services.hold_seats("CZ100", 1, user)

    paid = services.pay_order(order.id, user)

    assert paid.status == Order.Status.PAID
    order.refresh_from_db()
    assert order.status == Order.Status.PAID


def test_pay_twice_is_rejected(flight, user):
    order = services.hold_seats("CZ100", 1, user)
    services.pay_order(order.id, user)

    with pytest.raises(services.BookingError, match="not payable"):
        services.pay_order(order.id, user)


def test_pay_other_users_order_is_rejected(flight, user):
    # 另一个用户拿着别人的订单号来支付，应被当成“订单不存在”
    other = get_user_model().objects.create_user(username="other", password="testpass123")
    order = services.hold_seats("CZ100", 1, user)

    with pytest.raises(services.BookingError, match="order not found"):
        services.pay_order(order.id, other)

    order.refresh_from_db()
    assert order.status == Order.Status.HELD        # 状态没被改


def test_cancel_within_24h_is_rejected(flight, user):
    order = services.hold_seats("CZ100", 2, user)

    with pytest.raises(services.BookingError, match="24 hours"):
        services.cancel_order(order.id, user, now=flight.departure - timedelta(hours=2))

    order.refresh_from_db()
    flight.refresh_from_db()
    assert order.status == Order.Status.HELD
    assert flight.seats == 8


def test_cancel_paid_order_refunds_and_restores_seats(flight, user):
    order = services.hold_seats("CZ100", 2, user)
    services.pay_order(order.id, user)

    refund = services.cancel_order(order.id, user)

    assert refund == Decimal("2400.00")
    order.refresh_from_db()
    flight.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    assert flight.seats == 10


def test_cancel_held_order_refunds_nothing(flight, user):
    order = services.hold_seats("CZ100", 1, user)

    refund = services.cancel_order(order.id, user)

    assert refund == 0
    flight.refresh_from_db()
    assert flight.seats == 10


def test_double_cancel_is_rejected(flight, user):
    order = services.hold_seats("CZ100", 1, user)
    services.cancel_order(order.id, user)

    with pytest.raises(services.BookingError, match="already cancelled"):
        services.cancel_order(order.id, user)


def test_cancel_other_users_order_is_rejected(flight, user):
    other = get_user_model().objects.create_user(username="other", password="testpass123")
    order = services.hold_seats("CZ100", 1, user)

    with pytest.raises(services.BookingError, match="order not found"):
        services.cancel_order(order.id, other)


# ---------- 在线选座 ----------
def test_hold_auto_assigns_earliest_seats(flight, user):
    # 不传 seat_numbers 时按座位号顺序自动分配最早的可用座位
    first = services.hold_seats("CZ100", 2, user)
    second = services.hold_seats("CZ100", 1, user)

    assert first.seat_numbers == ["1A", "1B"]
    assert second.seat_numbers == ["1C"]
    assert services.seat_map("CZ100")["taken_seats"] == ["1A", "1B", "1C"]


def test_hold_with_selected_seats(flight, user):
    order = services.hold_seats("CZ100", 2, user, seat_numbers=["1C", "2A"])

    assert order.seat_numbers == ["1C", "2A"]
    seat_map = services.seat_map("CZ100")
    assert seat_map["taken_seats"] == ["1C", "2A"]
    assert seat_map["available_seats"] == ["1A", "1B", "1D", "1E", "1F", "2B", "2C", "2D"]


def test_hold_rejects_invalid_seat_selection(flight, user):
    # 数量不一致
    with pytest.raises(services.BookingError, match="does not match"):
        services.hold_seats("CZ100", 2, user, seat_numbers=["1A"])
    # 重复选同一个座位
    with pytest.raises(services.BookingError, match="duplicate"):
        services.hold_seats("CZ100", 2, user, seat_numbers=["1A", "1A"])
    # 航班上不存在的座位号
    with pytest.raises(services.BookingError, match="invalid seat number: 9Z"):
        services.hold_seats("CZ100", 1, user, seat_numbers=["9Z"])

    # 已经被别人占用的座位不能重复选
    services.hold_seats("CZ100", 1, user, seat_numbers=["1A"])
    with pytest.raises(services.BookingError, match="already taken: 1A"):
        services.hold_seats("CZ100", 1, user, seat_numbers=["1A"])

    flight.refresh_from_db()
    assert flight.seats == 9
    assert Order.objects.count() == 1


def test_hold_rejects_seat_numbers_of_wrong_type(flight, user):
    with pytest.raises(services.BookingError, match="list of seat labels"):
        services.hold_seats("CZ100", 1, user, seat_numbers="1A")

    assert Order.objects.count() == 0


def test_cancel_releases_selected_seat(flight, user):
    order = services.hold_seats("CZ100", 1, user, seat_numbers=["1A"])
    services.cancel_order(order.id, user)

    # 退票后 1A 被释放，可以再被其他订单选中
    again = services.hold_seats("CZ100", 1, user, seat_numbers=["1A"])

    assert again.seat_numbers == ["1A"]
    flight.refresh_from_db()
    assert flight.seats == 9


def test_hold_rejects_departed_flight(make_flight, user):
    make_flight("OLD1", seats=5, departure=timezone.now() - timedelta(hours=1))

    with pytest.raises(services.BookingError, match="flight has departed"):
        services.hold_seats("OLD1", 1, user)

    assert Order.objects.count() == 0


def test_cancel_boundary_is_exactly_24_hours(flight, user):
    # 正好提前 24 小时：允许退票
    order = services.hold_seats("CZ100", 1, user)
    assert services.cancel_order(order.id, user, now=flight.departure - timedelta(hours=24)) == 0

    # 提前 23:59:59：不允许退票
    order2 = services.hold_seats("CZ100", 1, user)
    with pytest.raises(services.BookingError, match="24 hours"):
        services.cancel_order(
            order2.id, user, now=flight.departure - timedelta(hours=24) + timedelta(seconds=1)
        )

    flight.refresh_from_db()
    assert flight.seats == 9


def test_pay_after_departure_is_rejected(make_flight, user):
    flight = make_flight("OLD2", seats=2, departure=timezone.now() - timedelta(hours=1))
    order = Order.objects.create(
        user=user, flight=flight, seats=1, amount=Decimal("1200.00"), seat_numbers=["1A"]
    )

    with pytest.raises(services.BookingError, match="after departure"):
        services.pay_order(order.id, user)

    order.refresh_from_db()
    assert order.status == Order.Status.HELD


def test_pay_cancelled_order_is_rejected(flight, user):
    order = services.hold_seats("CZ100", 1, user)
    services.cancel_order(order.id, user)

    with pytest.raises(services.BookingError, match="not payable"):
        services.pay_order(order.id, user)
