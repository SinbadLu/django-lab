# -*- coding: utf-8 -*-
"""
业务逻辑测试：不经过 HTTP，直接调用 services 里的函数，验证规则和数据库状态。

和接口测试的区别：这里测的是“规则本身”，请求参数校验、状态码之类不归这里管。
"""
from datetime import timedelta
from decimal import Decimal

import pytest

from booking import services
from booking.models import Order


def test_hold_seats_decreases_inventory_and_creates_order(flight):
    # 执行：占 3 个座
    order = services.hold_seats("CZ100", 3)

    # 断言：内存里的 flight 还是旧值，所以要 refresh_from_db 从数据库重新读
    flight.refresh_from_db()
    assert flight.seats == 7
    assert order.status == Order.Status.HELD
    assert order.amount == Decimal("3600.00")


def test_hold_rejects_non_positive_seats(db):
    # pytest.raises(异常类型, match=正则)：
    # 断言这段代码会抛 BookingError，并且异常消息里能匹配到 "positive integer"
    with pytest.raises(services.BookingError, match="positive integer"):
        services.hold_seats("CZ100", 0)

    # 失败不应留下任何订单
    assert Order.objects.count() == 0


def test_hold_unknown_flight_raises(db):
    with pytest.raises(services.BookingError, match="flight not found"):
        services.hold_seats("XX999", 1)

    assert Order.objects.count() == 0


def test_hold_overbooking_keeps_inventory(make_flight):
    flight = make_flight("MU200", seats=1)     # 只有 1 个座位

    with pytest.raises(services.BookingError, match="not enough seats"):
        services.hold_seats("MU200", 2)        # 买 2 个 → 超卖

    # 校验副作用：失败后库存不能被扣、不能有订单
    flight.refresh_from_db()
    assert flight.seats == 1
    assert Order.objects.count() == 0


def test_pay_order(flight):
    order = services.hold_seats("CZ100", 1)

    paid = services.pay_order(order.id)        # 返回值是更新后的订单对象

    assert paid.status == Order.Status.PAID
    order.refresh_from_db()
    assert order.status == Order.Status.PAID


def test_pay_twice_is_rejected(flight):
    order = services.hold_seats("CZ100", 1)
    services.pay_order(order.id)

    with pytest.raises(services.BookingError, match="not payable"):
        services.pay_order(order.id)


def test_cancel_within_24h_is_rejected(flight):
    order = services.hold_seats("CZ100", 2)

    # 传一个“起飞前 2 小时”的时间，触发 24 小时规则
    with pytest.raises(services.BookingError, match="24 hours"):
        services.cancel_order(order.id, now=flight.departure - timedelta(hours=2))

    # 退票失败后，订单状态和库存都不能变
    order.refresh_from_db()
    flight.refresh_from_db()
    assert order.status == Order.Status.HELD
    assert flight.seats == 8


def test_cancel_paid_order_refunds_and_restores_seats(flight):
    order = services.hold_seats("CZ100", 2)
    services.pay_order(order.id)               # 先支付，才能拿到退款

    refund = services.cancel_order(order.id)   # 不传 now，用真实当前时间（起飞在 3 天后，能退）

    assert refund == Decimal("2400.00")
    order.refresh_from_db()
    flight.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    assert flight.seats == 10                  # 座位还回去了


def test_cancel_held_order_refunds_nothing(flight):
    order = services.hold_seats("CZ100", 1)    # 没支付过

    refund = services.cancel_order(order.id)

    assert refund == 0                         # 未支付订单退票不退钱
    flight.refresh_from_db()
    assert flight.seats == 10


def test_double_cancel_is_rejected(flight):
    order = services.hold_seats("CZ100", 1)
    services.cancel_order(order.id)            # 第一次退票成功

    with pytest.raises(services.BookingError, match="already cancelled"):
        services.cancel_order(order.id)        # 第二次应该被拒
