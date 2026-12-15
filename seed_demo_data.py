# -*- coding: utf-8 -*-
"""
重置并填充演示数据（给 Postman / Apifox 练习用）。

用法（在 django-lab 目录下）：
    ..\\venv\\Scripts\\python.exe seed_demo_data.py

会清空现有订单和航班，然后重建三条：
    CZ100  广州 -> 北京  10 个座位
    MU200  广州 -> 北京  1 个座位
    CA300  广州 -> 上海  0 个座位（售罄）
    PERF1  广州 -> 深圳  10000 个座位（性能测试专用的下单航班）
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "flight_site.settings")
django.setup()

from datetime import timedelta  # noqa: E402

from django.utils import timezone  # noqa: E402

from accounts.models import User  # noqa: E402
from booking.models import Flight, Order  # noqa: E402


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
    Flight.objects.create(code="CA300", origin="广州", destination="上海",
                          departure=departure, price="800.00", seats=0)
    Flight.objects.create(code="PERF1", origin="广州", destination="深圳",
                          departure=departure, price="500.00", seats=10000)
    print("seeded:", list(Flight.objects.values_list("code", "seats")))


if __name__ == "__main__":
    main()
