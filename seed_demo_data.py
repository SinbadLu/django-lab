# -*- coding: utf-8 -*-
"""
重置并填充演示数据（给网页演示、Apifox/Postman 接口断言和 Locust 压测用）。

用法（在 django-lab 目录下）：
    ..\\venv\\Scripts\\python.exe seed_demo_data.py

会清空现有订单和航班，然后重建：
    CZ100  广州 -> 北京  余票 10（总座位 10）
    MU200  广州 -> 北京  余票 1（总座位 1）
    CA300  广州 -> 上海  余票 0（10 个座位都已被 demo 用户购买，用来演示售罄）
    PERF1  广州 -> 深圳  余票 10000（性能测试专用的下单航班）
并创建演示账号 demo / demo12345（手机号 13800000000，可用于手机号登录）。
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "flight_site.settings")
django.setup()

from datetime import timedelta  # noqa: E402

from django.utils import timezone  # noqa: E402

from accounts.models import User  # noqa: E402
from booking.models import Flight, Order  # noqa: E402
from booking.seats import seat_labels  # noqa: E402


def main():
    Order.objects.all().delete()
    Flight.objects.all().delete()

    # 演示账号：Apifox 的 Basic 认证、Locust 压测、手工登录都用它
    demo, _ = User.objects.get_or_create(username="demo")
    demo.phone = "13800000000"
    demo.set_password("demo12345")
    demo.save()

    departure = timezone.now() + timedelta(days=3)
    Flight.objects.create(code="CZ100", origin="广州", destination="北京",
                          departure=departure, price="1200.00", seats=10)
    Flight.objects.create(code="MU200", origin="广州", destination="北京",
                          departure=departure, price="900.00", seats=1)
    ca300 = Flight.objects.create(code="CA300", origin="广州", destination="上海",
                                  departure=departure, price="800.00", seats=0)
    Flight.objects.create(code="PERF1", origin="广州", destination="深圳",
                          departure=departure, price="500.00", seats=10000)

    # CA300 展示“已售罄”：10 个座位全部被 demo 用户买走。
    # 总座位数 = 剩余 0 + 未取消订单 10 = 10，座位图会显示 10 个已占座位。
    # price 在 create() 时是字符串，从数据库重新读一次才能拿到 Decimal 再做乘法。
    ca300.refresh_from_db()
    Order.objects.create(
        user=demo,
        flight=ca300,
        seats=10,
        status=Order.Status.PAID,
        amount=ca300.price * 10,
        seat_numbers=seat_labels(10),
    )

    print("seeded:", list(Flight.objects.values_list("code", "seats")))


if __name__ == "__main__":
    main()
