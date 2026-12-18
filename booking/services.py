# -*- coding: utf-8 -*-
"""
业务逻辑层：占座、选座、支付、退票的规则都写在这里。

每个操作都带上 user：订单属于某个用户，只有本人能支付/退票自己的订单。

并发控制的核心：所有会改动某个航班库存的操作，都先对 Flight 行做
SELECT ... FOR UPDATE（行锁），拿到锁之后再读已占座位、扣库存、写订单。
在 MySQL InnoDB 下这能把同一航班的写操作串行化；SQLite 不支持行锁，
`select_for_update()` 会被忽略，并发写会报 database is locked，所以生产/压测用 MySQL。
"""
from datetime import timedelta

from django.db import transaction      # 数据库事务
from django.utils import timezone      # Django 的“当前时间”（带时区）

from .models import Flight, Order
from .seats import seat_labels


class BookingError(Exception):
    """业务规则不满足时抛出。视图捕获它，转成 400/404 响应。"""


def _seat_snapshot(flight):
    """
    读出这个航班当前被占用的座位号集合与已售座位数。

    只统计未取消订单（held + paid 都占着座位，cancelled 已释放）。
    注意：调用方通常已经对这个 Flight 加了行锁，保证读到的是最新状态。
    """
    taken = set()
    occupied = 0
    active_orders = (
        Order.objects.filter(flight=flight)
        .exclude(status=Order.Status.CANCELLED)
        .values_list("seat_numbers", "seats")
    )
    for seat_numbers, seats in active_orders:
        taken.update(seat_numbers or ())
        occupied += seats
    return taken, occupied


@transaction.atomic
def hold_seats(flight_code, seats, user, seat_numbers=None):
    """
    占座下单：校验 -> 锁定航班行 -> 计算座位 -> 扣库存 -> 创建订单。

    seat_numbers:
      - None：不指定座位，按座位号顺序自动分配最早的可用座位（快速下单/压测用）；
      - list[str]：用户在线选中的座位号，例如 ["1A", "1C"]，必须与 seats 数量一致。

    返回创建的 Order（status=held，seat_numbers 已保存）。
    """
    if not isinstance(seats, int) or isinstance(seats, bool) or seats <= 0:
        raise BookingError("seats must be a positive integer")
    if seat_numbers is not None:
        if not isinstance(seat_numbers, (list, tuple)) or not all(isinstance(s, str) for s in seat_numbers):
            raise BookingError("seat_numbers must be a list of seat labels")
        seat_numbers = list(seat_numbers)

    try:
        # select_for_update()：事务内给这行加锁，避免并发超卖/重复选座
        flight = Flight.objects.select_for_update().get(code=flight_code)
    except Flight.DoesNotExist:
        raise BookingError("flight not found")

    if flight.departure <= timezone.now():
        raise BookingError("flight has departed")

    if seats > flight.seats:
        raise BookingError("not enough seats")

    taken, occupied = _seat_snapshot(flight)
    # 总座位数 = 剩余座位 + 未取消订单座位数；和 seats.py 里的不变量保持一致
    capacity = flight.seats + occupied
    all_labels = seat_labels(capacity)

    if seat_numbers is None:
        # 自动分配：按座位号顺序取最早的可用座位
        chosen = [label for label in all_labels if label not in taken][:seats]
        if len(chosen) < seats:
            # 理论上 seats <= flight.seats 时一定够；这里兜底防止座位数据不一致
            raise BookingError("not enough seats")
    else:
        if len(seat_numbers) != seats:
            raise BookingError("seat count does not match seat_numbers")
        if len(set(seat_numbers)) != len(seat_numbers):
            raise BookingError("duplicate seat numbers")
        invalid = [label for label in seat_numbers if label not in all_labels]
        if invalid:
            raise BookingError(f"invalid seat number: {sorted(invalid)[0]}")
        conflict = [label for label in seat_numbers if label in taken]
        if conflict:
            raise BookingError(f"seat already taken: {sorted(conflict)[0]}")
        chosen = seat_numbers

    flight.seats -= seats
    flight.save(update_fields=["seats"])
    return Order.objects.create(
        user=user,
        flight=flight,
        seats=seats,
        amount=flight.price * seats,
        seat_numbers=chosen,
    )


@transaction.atomic
def seat_map(flight_code):
    """
    查询某航班的座位图：总座位数、可用座位、已占座位。

    只读接口，返回字典给视图直接序列化。总座位数和 hold_seats 使用同一个不变量推导，
    保证「座位图上的可用数」和「flight.seats 剩余数」一致。
    """
    try:
        flight = Flight.objects.get(code=flight_code)
    except Flight.DoesNotExist:
        raise BookingError("flight not found")

    taken, occupied = _seat_snapshot(flight)
    capacity = flight.seats + occupied
    labels = seat_labels(capacity)
    return {
        "flight_code": flight.code,
        "capacity": capacity,
        "remaining": flight.seats,
        "available_seats": [label for label in labels if label not in taken],
        "taken_seats": [label for label in labels if label in taken],
    }


@transaction.atomic
def pay_order(order_id, user):
    """支付：只能支付自己的、状态为 held、且还没起飞的订单。"""
    try:
        # 查询时带上 user 条件：别人的订单查不到，统一当“不存在”处理。
        # 只锁订单行，不锁航班行：支付不改库存，没必要阻塞同航班的其他下单。
        order = Order.objects.select_for_update().get(pk=order_id, user=user)
    except Order.DoesNotExist:
        raise BookingError("order not found")

    if order.status != Order.Status.HELD:
        raise BookingError("order is not payable")
    if order.flight.departure <= timezone.now():
        raise BookingError("order cannot be paid after departure")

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

    # 起飞前 24 小时内（含已起飞）不允许退票；正好提前 24 小时可以退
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
