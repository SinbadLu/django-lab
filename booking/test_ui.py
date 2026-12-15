# -*- coding: utf-8 -*-
"""
UI 自动化测试：Playwright 驱动真实浏览器，走“登录 → 查航班 → 选座下单 → 支付 → 退票”流程。
数据要提交到数据库才能被 live_server 线程看到，所以用 transaction=True。
"""
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from playwright.sync_api import expect

from booking.models import Flight, Order

pytestmark = pytest.mark.django_db(transaction=True)

PASSWORD = "StrongPass123"


def create_user(username="tester"):
    return get_user_model().objects.create_user(username=username, password=PASSWORD)


def create_flight(code="CZ100", seats=10):
    return Flight.objects.create(
        code=code,
        origin="广州",
        destination="北京",
        departure=timezone.now() + timedelta(days=3),
        price="1200.00",
        seats=seats,
    )


def login(page, live_server, username="tester"):
    """在登录页填用户名密码，登录成功后会跳到 /ui/。"""
    page.goto(f"{live_server.url}/accounts/login/")
    page.fill("input[name=username]", username)
    page.fill("input[name=password]", PASSWORD)
    page.click("button[type=submit]")
    page.wait_for_url(f"{live_server.url}/ui/")


def test_ui_requires_login(client):
    resp = client.get("/ui/")

    assert resp.status_code == 302
    assert resp.url.startswith("/accounts/login/")


def test_search_book_pay_cancel_in_browser(page, live_server):
    create_user()
    flight = create_flight()
    login(page, live_server)

    # 页面加载后自动查询：结果表格里出现 CZ100
    expect(page.get_by_test_id("results")).to_contain_text("CZ100")

    # 选 2 张票并下单
    page.get_by_test_id("seats-CZ100").select_option("2")
    page.get_by_test_id("book-CZ100").click()
    expect(page.get_by_test_id("message")).to_contain_text("下单成功")

    # 数据库里看到了订单，库存从 10 变成 8
    flight.refresh_from_db()
    assert flight.seats == 8
    order = Order.objects.get(flight=flight)
    assert order.user.username == "tester"

    # “我的订单”表格里出现这笔订单，状态是待支付
    row = page.locator(f'[data-order-id="{order.id}"]')
    expect(row).to_contain_text("CZ100")
    expect(row).to_contain_text("待支付")

    # 点支付 → 状态变已支付
    page.get_by_test_id(f"pay-{order.id}").click()
    expect(row).to_contain_text("已支付")

    # 点退票 → 状态变已取消，座位还回去
    page.get_by_test_id(f"cancel-{order.id}").click()
    expect(row).to_contain_text("已取消")
    expect(page.get_by_test_id("message")).to_contain_text("退票成功")

    flight.refresh_from_db()
    assert flight.seats == 10


def test_empty_search_shows_hint(page, live_server):
    create_user()
    login(page, live_server)

    page.get_by_test_id("search").click()

    expect(page.get_by_test_id("message")).to_contain_text("暂无符合条件的航班")
