# -*- coding: utf-8 -*-
"""
requests 黑盒接口测试：不经过 Django 测试客户端，真实走 HTTP + Cookie/CSRF。

和 test_api.py 的区别：
  - test_api.py 用 Django test Client 在进程内模拟请求，适合快速覆盖接口逻辑；
  - 这里用 requests 走 `live_server` 起的真实 HTTP 服务，验证真实链路：
    登录表单拿 Session + CSRF Cookie -> 带 X-CSRFToken 下单 -> 支付 -> 退票。

数据要真正提交，live_server 的线程才能查到，所以用 transaction=True。
"""
from datetime import timedelta

import pytest
import requests
from django.contrib.auth import get_user_model
from django.utils import timezone

from booking.models import Flight, Order

pytestmark = pytest.mark.django_db(transaction=True)

PASSWORD = "StrongPass123"


def create_user(username="http-tester", phone="13900000000"):
    return get_user_model().objects.create_user(username=username, phone=phone, password=PASSWORD)


def create_flight(code="CZ100", seats=10):
    return Flight.objects.create(
        code=code,
        origin="广州",
        destination="北京",
        departure=timezone.now() + timedelta(days=3),
        price="1200.00",
        seats=seats,
    )


def test_http_public_search_and_basic_auth(live_server):
    create_user()
    create_flight()
    base = live_server.url

    # 未登录调用写接口：401（不能只靠前端藏按钮来保证安全）
    anonymous = requests.post(
        f"{base}/api/orders/",
        json={"flight_code": "CZ100", "seats": 1},
        timeout=5,
    )
    assert anonymous.status_code == 401

    # Basic Auth：Apifox/Postman/Locust 这类工具用的认证方式；这里验证手机号也能登录
    created = requests.post(
        f"{base}/api/orders/",
        json={"flight_code": "CZ100", "seats": 1, "seat_numbers": ["2A"]},
        auth=("13900000000", PASSWORD),
        timeout=5,
    )
    assert created.status_code == 201
    body = created.json()
    assert body["seat_numbers"] == ["2A"]
    assert body["status"] == "held"

    # 公开查询接口能查到真实库存变化
    searched = requests.get(
        f"{base}/api/flights/",
        params={"origin": "广州", "destination": "北京"},
        timeout=5,
    )
    assert searched.status_code == 200
    items = searched.json()["items"]
    assert any(item["code"] == "CZ100" and item["seats"] == 9 for item in items)


def test_http_session_login_select_seats_pay_cancel(live_server):
    create_user()
    flight = create_flight()
    base = live_server.url
    session = requests.Session()

    # 1. 打开登录页，拿 CSRF Cookie
    login_page = session.get(f"{base}/accounts/login/", timeout=5)
    assert login_page.status_code == 200
    csrf = session.cookies.get("csrftoken")
    assert csrf

    # 2. 提交登录表单：成功后 302 跳到 /ui/，Session 登录态写进 Cookie
    login = session.post(
        f"{base}/accounts/login/",
        data={"username": "http-tester", "password": PASSWORD, "csrfmiddlewaretoken": csrf},
        headers={"Referer": f"{base}/accounts/login/"},
        allow_redirects=False,
        timeout=5,
    )
    assert login.status_code == 302
    assert login.headers["Location"] == "/ui/"

    # 3. 打开预订页（页面需要登录），拿登录后的新 CSRF Token
    ui = session.get(f"{base}/ui/", timeout=5)
    assert ui.status_code == 200
    assert "畅游" in ui.text
    csrf = session.cookies.get("csrftoken")
    assert csrf
    headers = {"X-CSRFToken": csrf, "Referer": f"{base}/ui/"}

    # 4. 选座下单：JSON + X-CSRFToken
    created = session.post(
        f"{base}/api/orders/",
        json={"flight_code": "CZ100", "seats": 2, "seat_numbers": ["1C", "2D"]},
        headers=headers,
        timeout=5,
    )
    assert created.status_code == 201
    order = created.json()
    assert order["seat_numbers"] == ["1C", "2D"]

    # 5. 支付 -> 退票，验证退款金额
    paid = session.post(f"{base}/api/orders/{order['id']}/pay/", headers=headers, timeout=5)
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"

    cancelled = session.post(f"{base}/api/orders/{order['id']}/cancel/", headers=headers, timeout=5)
    assert cancelled.status_code == 200
    assert cancelled.json()["refund"] == 2400.0

    # 6. 数据库副作用：退票后库存恢复
    flight.refresh_from_db()
    assert flight.seats == 10
    assert Order.objects.get(pk=order["id"]).status == Order.Status.CANCELLED
