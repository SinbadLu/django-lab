# -*- coding: utf-8 -*-
"""
并发测试：验证「不会超卖」和「同一个座位不会被两个订单同时占走」。

为什么只在 MySQL 跑？
  - MySQL InnoDB 的 SELECT ... FOR UPDATE 是真正的行锁，能把同一航班的写操作串行化；
  - SQLite 的 select_for_update() 会被 Django 忽略（整库写锁），并发写会直接报
    database is locked，测不出行锁语义。CI 的 SQLite 任务会跳过这两条，MySQL 任务会跑。

每个线程会拿到自己独立的数据库连接；线程结束后用 connections.close_all() 释放。
"""
import threading

import pytest
from django.db import connection, connections

from booking import services
from booking.models import Order

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(
        connection.vendor != "mysql",
        reason="SELECT FOR UPDATE 的行锁语义只在 MySQL 上验证；SQLite 会跳过",
    ),
]


def run_concurrently(worker_count, target):
    """启动 worker_count 个线程，用 Barrier 让它们尽量同时开始，收集每个线程的结果。"""
    barrier = threading.Barrier(worker_count)
    results = []
    results_lock = threading.Lock()

    def worker():
        try:
            barrier.wait(timeout=10)
            outcome = target()
        except Exception as exc:                      # 记录失败原因，交给断言判断
            outcome = f"{type(exc).__name__}: {exc}"
        finally:
            # 当前线程的数据库连接必须关闭，否则连接会泄漏，也可能影响结果
            connections.close_all()
        with results_lock:
            results.append(outcome)

    threads = [threading.Thread(target=worker) for _ in range(worker_count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    return results


def test_concurrent_bookings_never_oversell(make_flight, user):
    # 只有 3 个座位，8 个线程同时各买 1 张：最多成功 3 单，库存不能变成负数
    flight = make_flight("RACE1", seats=3)

    results = run_concurrently(8, lambda: services.hold_seats("RACE1", 1, user).id)

    success_ids = [item for item in results if isinstance(item, int)]
    errors = [item for item in results if not isinstance(item, int)]
    assert len(success_ids) == 3, errors
    assert Order.objects.filter(flight=flight).count() == 3
    flight.refresh_from_db()
    assert flight.seats == 0
    assert all("not enough seats" in error for error in errors)


def test_concurrent_same_seat_only_one_wins(make_flight, user):
    # 10 个座位的航班，5 个线程同时抢同一个座位 1A：只能有 1 单成功
    flight = make_flight("RACE2", seats=10)

    results = run_concurrently(
        5, lambda: services.hold_seats("RACE2", 1, user, seat_numbers=["1A"]).id
    )

    success_ids = [item for item in results if isinstance(item, int)]
    errors = [item for item in results if not isinstance(item, int)]
    assert len(success_ids) == 1, errors
    assert len(errors) == 4, errors
    assert all("seat already taken: 1A" in error for error in errors)
    assert Order.objects.filter(flight=flight).count() == 1
    assert Order.objects.get(flight=flight).seat_numbers == ["1A"]
    flight.refresh_from_db()
    assert flight.seats == 9
