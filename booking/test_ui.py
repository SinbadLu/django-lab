# -*- coding: utf-8 -*-
"""
UI 自动化测试：用 Playwright 驱动真实浏览器，走一遍“查询航班 -> 下单”的页面流程。

和前面测试的区别：
  接口测试用 Django 的 client 直接发请求，看不见页面；
  UI 测试打开真实浏览器，模拟用户输入、点击、等待页面响应，再断言页面上的文字。
"""
from datetime import timedelta

import pytest
from django.utils import timezone
from playwright.sync_api import expect

from booking.models import Flight

# transaction=True：数据会真正提交，这样 live_server 那个线程里的视图才能查到
pytestmark = pytest.mark.django_db(transaction=True)


def create_flight(code="CZ100", seats=10):
    return Flight.objects.create(
        code=code,
        origin="广州",
        destination="北京",
        departure=timezone.now() + timedelta(days=3),
        price="1200.00",
        seats=seats,
    )


def test_search_and_book_flight_in_browser(page, live_server):
    flight = create_flight()

    # page 是 pytest-playwright 提供的夹具（一个真实浏览器标签页）
    # live_server 是 pytest-django 提供的夹具（跑起一个真的 Django 服务）
    page.goto(f"{live_server.url}/ui/")

    # 页面加载后会自动查一次：断言结果表格里出现了 CZ100（expect 会自动等待元素出现）
    expect(page.get_by_test_id("results")).to_contain_text("CZ100")

    # 模拟用户改查询条件并点“查询”
    page.get_by_test_id("origin").fill("广州")
    page.get_by_test_id("destination").fill("北京")
    page.get_by_test_id("search").click()

    # 点 CZ100 那一行的“下单”按钮，断言页面提示下单成功
    page.get_by_test_id("book-CZ100").click()
    expect(page.get_by_test_id("message")).to_contain_text("下单成功")

    # 最后回数据库确认库存真的少了一张
    flight.refresh_from_db()
    assert flight.seats == 9


def test_empty_search_shows_hint(page, live_server):
    # 数据库里没有任何航班
    page.goto(f"{live_server.url}/ui/")
    page.get_by_test_id("search").click()

    expect(page.get_by_test_id("message")).to_contain_text("暂无符合条件的航班")
