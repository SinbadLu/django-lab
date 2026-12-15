# -*- coding: utf-8 -*-
"""
业务逻辑层：占座、支付、退票的规则都写在这里。

为什么不写在 views.py 里？
  1. 视图只负责 HTTP（解析请求、返回 JSON）；规则放在这里，可以脱离 HTTP 直接测；
  2. 多个接口/脚本可以复用同一套规则；
  3. 事务边界放在这里，保证“扣库存 + 建订单”要么都成功、要么都不做。
"""
from datetime import timedelta

from django.db import transaction      # 数据库事务
from django.utils import timezone      # Django 的“当前时间”（带时区）

from .models import Flight, Order


class BookingError(Exception):
    """业务规则不满足时抛出。视图捕获它，转成 400/404 响应。"""


@transaction.atomic
def hold_seats(flight_code, seats):
    """
    占座下单：校验 -> 锁定航班行 -> 扣库存 -> 创建订单。

    @transaction.atomic 让整个函数在一个数据库事务里执行：
      - 函数正常返回 => 提交事务，所有写入生效；
      - 中途抛异常   => 回滚事务，之前的写入全部撤销（比如扣了库存但建订单失败，会恢复库存）。
    """
    # 先校验参数。注意 bool 是 int 的子类（True == 1），所以要单独排除 True/False
    if not isinstance(seats, int) or isinstance(seats, bool) or seats <= 0:
        raise BookingError("seats must be a positive integer")

    try:
        # select_for_update()：在事务内给查到的行加锁，别的并发事务得等本事务结束才能改这行。
        # SQLite 不支持行锁会忽略它；MySQL/PostgreSQL 上能避免并发超卖。
        flight = Flight.objects.select_for_update().get(code=flight_code)
    except Flight.DoesNotExist:
        # .get() 查不到时抛 DoesNotExist，这里转成业务异常
        raise BookingError("flight not found")

    if seats > flight.seats:
        raise BookingError("not enough seats")       # 抛出后事务回滚，库存不会被扣

    flight.seats -= seats
    # update_fields 只更新 seats 这一列，避免把其他字段覆盖成旧值
    flight.save(update_fields=["seats"])

    # Decimal 乘 int 结果仍是 Decimal
    return Order.objects.create(flight=flight, seats=seats, amount=flight.price * seats)


@transaction.atomic
def pay_order(order_id):
    """支付：只有 held（已占座未支付）状态才能支付。"""
    try:
        order = Order.objects.select_for_update().get(pk=order_id)
    except Order.DoesNotExist:
        raise BookingError("order not found")

    if order.status != Order.Status.HELD:
        raise BookingError("order is not payable")

    order.status = Order.Status.PAID
    order.save(update_fields=["status"])
    return order


@transaction.atomic
def cancel_order(order_id, now=None):
    """
    退票：校验状态与 24 小时时限 -> 还座 -> 已支付才退款。

    now 参数是为了可测试：不传时用真实当前时间，测试里可以传一个固定时间，
    来模拟“起飞前 2 小时”等场景。
    """
    now = now or timezone.now()

    try:
        # select_related("flight")：一次 SQL 把关联的航班也查出来，避免后面再查一次库
        order = Order.objects.select_for_update().select_related("flight").get(pk=order_id)
    except Order.DoesNotExist:
        raise BookingError("order not found")

    if order.status == Order.Status.CANCELLED:
        raise BookingError("order already cancelled")

    # timedelta(hours=24) 表示 24 小时的时间差；相减得到 timedelta 再和它比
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
