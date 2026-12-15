# -*- coding: utf-8 -*-
"""
业务逻辑测试：不经过 HTTP，直接调 services 里的函数，验证规则和数据库状态。
每个操作都要带 user（订单归属），所以测试里用 conftest 的 user 夹具。
"""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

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
