# -*- coding: utf-8 -*-
"""
UI 自动化测试：Playwright 驱动真实浏览器，走“登录 → 查航班 → 选座下单 → 支付 → 退票”。

页面元素和操作封装在 booking/pages.py（LoginPage、FlightsPage），
所以这里只写业务流程，不直接写 CSS 选择器。
数据要真正提交到数据库才能被 live_server 线程看到，所以用 transaction=True。
"""
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from playwright.sync_api import expect

from booking.models import Flight, Order
from booking.pages import FlightsPage, LoginPage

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
    # 用页面对象走真实登录表单，登录成功后页面会跳到 /ui/
    LoginPage(page).open(live_server.url).login(username, PASSWORD)


def test_ui_requires_login(client):
    # 这是非浏览器测试：用 Django client 验证未登录访问 /ui/ 会 302 跳登录页
    resp = client.get("/ui/")

    assert resp.status_code == 302
    assert resp.url.startswith("/accounts/login/")


def test_search_book_pay_cancel_in_browser(page, live_server):
    create_user()
    flight = create_flight()
    login(page, live_server)

    flights = FlightsPage(page)

    # 页面加载后自动查询：结果表格里出现 CZ100
    expect(flights.results).to_contain_text("CZ100")

    # 选 2 张票并下单（页面对象里会选下拉框、点按钮）
    flights.book("CZ100", seats=2)
    expect(flights.message).to_contain_text("下单成功")

    # 数据库里看到了订单，库存从 10 变成 8
    flight.refresh_from_db()
    assert flight.seats == 8
    order = Order.objects.get(flight=flight)
    assert order.user.username == "tester"

    # “我的订单”表格里出现这笔订单，状态是待支付
    row = flights.order_row(order.id)
    expect(row).to_contain_text("CZ100")
    expect(row).to_contain_text("待支付")

    # 点支付 → 状态变已支付
    flights.pay(order.id)
    expect(row).to_contain_text("已支付")

    # 点退票 → 状态变已取消，座位还回去
    flights.cancel(order.id)
    expect(row).to_contain_text("已取消")
    expect(flights.message).to_contain_text("退票成功")

    flight.refresh_from_db()
    assert flight.seats == 10


def test_empty_search_shows_hint(page, live_server):
    create_user()
    login(page, live_server)

    flights = FlightsPage(page)
    flights.search()          # 没有航班：点查询，页面提示“暂无符合条件的航班”

    expect(flights.message).to_contain_text("暂无符合条件的航班")


def test_select_seats_in_browser(page, live_server):
    """在线选座：打开座位图 -> 选 1C、2D -> 确认下单 -> 数据库保存座位号。"""
    create_user()
    flight = create_flight()
    login(page, live_server)

    flights = FlightsPage(page)
    expect(flights.results).to_contain_text("CZ100")

    flights.open_seat_selection("CZ100")
    expect(flights.seat_panel).to_contain_text("在线选座")
    flights.select_seats(["1C", "2D"])
    expect(page.get_by_test_id("selected-seats")).to_contain_text("1C")

    flights.confirm_seat_selection()
    expect(flights.message).to_contain_text("下单成功")
    expect(flights.message).to_contain_text("1C")

    order = Order.objects.get(flight=flight)
    assert order.seat_numbers == ["1C", "2D"]
    assert order.status == Order.Status.HELD

    # 我的订单里能看到具体座位；库存从 10 变成 8
    expect(flights.order_row(order.id)).to_contain_text("1C")
    flight.refresh_from_db()
    assert flight.seats == 8
