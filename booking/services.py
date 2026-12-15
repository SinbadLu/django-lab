# -*- coding: utf-8 -*-
"""
业务逻辑层：占座、支付、退票的规则都写在这里。

每个操作都带上 user：订单属于某个用户，只有本人能支付/退票自己的订单。
"""
from datetime import timedelta

from django.db import transaction      # 数据库事务
from django.utils import timezone      # Django 的“当前时间”（带时区）

from .models import Flight, Order


class BookingError(Exception):
    """业务规则不满足时抛出。视图捕获它，转成 400/404 响应。"""


@transaction.atomic
def hold_seats(flight_code, seats, user):
    """占座下单：校验 -> 锁定航班行 -> 扣库存 -> 创建订单。"""
    if not isinstance(seats, int) or isinstance(seats, bool) or seats <= 0:
        raise BookingError("seats must be a positive integer")

    try:
        # select_for_update()：事务内给这行加锁，避免并发超卖
        flight = Flight.objects.select_for_update().get(code=flight_code)
    except Flight.DoesNotExist:
        raise BookingError("flight not found")

    if seats > flight.seats:
        raise BookingError("not enough seats")

    flight.seats -= seats
    flight.save(update_fields=["seats"])
    return Order.objects.create(user=user, flight=flight, seats=seats, amount=flight.price * seats)


@transaction.atomic
def pay_order(order_id, user):
    """支付：只能支付自己的、状态为 held 的订单。"""
    try:
        # 查询时带上 user 条件：别人的订单查不到，统一当“不存在”处理
        order = Order.objects.select_for_update().get(pk=order_id, user=user)
    except Order.DoesNotExist:
        raise BookingError("order not found")

    if order.status != Order.Status.HELD:
        raise BookingError("order is not payable")

    order.status = Order.Status.PAID
    order.save(update_fields=["status"])
    return order


@transaction.atomic
def cancel_order(order_id, user, now=None):
    """退票：只能退自己的订单；检查是否已取消、是否在起飞前 24 小时内。"""
    now = now or timezone.now()

    try:
        order = Order.objects.select_for_update().select_related("flight").get(pk=order_id, user=user)
    except Order.DoesNotExist:
        raise BookingError("order not found")

    if order.status == Order.Status.CANCELLED:
        raise BookingError("order already cancelled")

    if order.flight.departure - now < timedelta(hours=24):
        raise BookingError("cannot cancel within 24 hours of departure")

    flight = order.flight
    flight.seats += order.seats
    flight.save(update_fields=["seats"])

    # 只有付过款的订单才退款；held 订单没付钱，退 0
    refund = order.amount if order.status == Order.Status.PAID else 0

    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status"])
    return refund
