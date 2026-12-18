# -*- coding: utf-8 -*-
"""
模型测试：验证字段、默认值、唯一约束、外键关系。

这些用例通过 make_flight / flight 夹具间接拿到 db 夹具，所以可以访问数据库。
每条用例结束后，pytest-django 会回滚事务，数据库恢复原样。
"""
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from booking.models import Flight, Order


def test_flight_fields(make_flight):
    # 准备：造一个航班
    flight = make_flight("CZ100", seats=8)

    assert flight.pk is not None          # 有主键 id 说明真的写进数据库了

    # create() 时传入的 price 是字符串 "1200.00"，内存里的属性还是字符串；
    # 从数据库重新读一次后，字段才会按模型定义转成 Decimal 类型。
    flight.refresh_from_db()
    assert flight.price == Decimal("1200.00")

    # 也可以用 ORM 重新按条件查：Flight.objects.get(code=...)
    assert Flight.objects.get(code="CZ100").seats == 8


def test_flight_code_is_unique(make_flight):
    make_flight("CZ100")

    # 再插同样的航班号会触发数据库的唯一约束，Django 抛出 IntegrityError。
    # 注意：IntegrityError 之后当前事务会失效；包一层 transaction.atomic() 当“保存点”，
    # 失败只回滚这一小节，用例后面的代码（以及 pytest 的清理）还能正常执行。
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            make_flight("CZ100")


def test_order_defaults_and_relation(flight, user):
    # 直接通过 Order.objects.create 造订单，不填 status/created_at，用默认值
    order = Order.objects.create(user=user, flight=flight, seats=2, amount=Decimal("2400.00"))

    assert order.status == Order.Status.HELD        # 默认状态是 held
    assert order.created_at is not None             # auto_now_add 自动填了创建时间
    assert order.user == user                       # 订单归属当前用户
    assert user.orders.count() == 1                 # user.orders 是反向查询名

    # 通过 ForeignKey 的 related_name 反查：flight.orders 是它所有订单的反向管理器
    assert flight.orders.count() == 1
    assert list(flight.orders.all()) == [order]


def test_phone_is_unique_in_database(db):
    # 自定义用户模型把手机号设成唯一；数据库层也会拒绝重复手机号
    User = get_user_model()
    User.objects.create_user(username="alice", phone="13800000000", password="StrongPass123")

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            User.objects.create_user(username="bob", phone="13800000000", password="StrongPass123")


def test_flight_with_orders_cannot_be_deleted(flight, user):
    # Order.flight 是 on_delete=PROTECT：有订单的航班不允许删除，避免订单指向不存在的航班
    Order.objects.create(user=user, flight=flight, seats=1, amount=Decimal("1200.00"))

    with pytest.raises(ProtectedError):
        with transaction.atomic():
            flight.delete()
