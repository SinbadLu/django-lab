# -*- coding: utf-8 -*-
"""
接口测试：用 Django 的 client 夹具发请求，验证状态码、JSON 响应和数据库副作用。

接口现在用 DRF 实现并加了登录校验：
  - 查询航班是公开接口；
  - 下单、支付、退票、查我的订单必须登录（client.force_login(user) 模拟已登录）。
"""
from django.contrib.auth import get_user_model

from booking.models import Order


# ---------- 公开接口 ----------
def test_list_flights_is_public(client, flight, make_flight):
    make_flight("MU200", seats=1)

    resp = client.get("/api/flights/", {"origin": "广州", "destination": "北京"})

    assert resp.status_code == 200
    data = resp.json()
    assert {item["code"] for item in data["items"]} == {"CZ100", "MU200"}

    item = data["items"][0]
    for field in ("id", "code", "origin", "destination", "departure", "price", "seats"):
        assert field in item


def test_list_flights_hides_sold_out(client, make_flight):
    make_flight("CA300", seats=0)

    resp = client.get("/api/flights/", {"origin": "广州", "destination": "北京"})

    assert resp.json()["items"] == []


def test_list_flights_missing_params_returns_400(client):
    resp = client.get("/api/flights/")

    assert resp.status_code == 400
    assert "origin" in resp.json()["error"]


def test_flight_detail(client, flight):
    assert client.get("/api/flights/CZ100/").json()["code"] == "CZ100"

    resp = client.get("/api/flights/XX999/")
    assert resp.status_code == 404
    assert resp.json()["error"] == "flight not found"


# ---------- 登录校验 ----------
def test_create_order_requires_login(client, flight, post_json):
    # 没登录就下单：DRF 的 IsAuthenticated 返回 401
    resp = post_json("/api/orders/", {"flight_code": "CZ100", "seats": 2})

    assert resp.status_code == 401
    assert Order.objects.count() == 0


# ---------- 下单 ----------
def test_create_order_returns_201_and_uses_seats(client, user, flight, post_json):
    client.force_login(user)                    # 模拟已登录用户

    resp = post_json("/api/orders/", {"flight_code": "CZ100", "seats": 2})

    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "held"
    assert body["amount"] == 2400.0

    # 数据库副作用：库存减少、订单归属当前用户
    flight.refresh_from_db()
    assert flight.seats == 8
    assert Order.objects.get(pk=body["id"]).user == user


def test_create_order_rejects_bad_payload(client, user, make_flight, post_json):
    make_flight("MU200", seats=1)
    client.force_login(user)

    # 类型不对：seats 传成字符串
    resp = post_json("/api/orders/", {"flight_code": "MU200", "seats": "2"})
    assert resp.status_code == 400

    # 业务规则不满足：超卖
    resp = post_json("/api/orders/", {"flight_code": "MU200", "seats": 2})
    assert resp.status_code == 400
    assert resp.json()["error"] == "not enough seats"

    assert Order.objects.count() == 0


def test_invalid_json_returns_400(client, user):
    client.force_login(user)

    resp = client.post("/api/orders/", data="not-json", content_type="application/json")

    assert resp.status_code == 400
    assert resp.json()["error"] == "invalid JSON body"


# ---------- 支付 / 退票 / 订单列表 ----------
def test_pay_then_cancel_flow(client, user, flight, post_json):
    client.force_login(user)
    order = post_json("/api/orders/", {"flight_code": "CZ100", "seats": 2}).json()

    pay = client.post(f"/api/orders/{order['id']}/pay/")
    assert pay.status_code == 200
    assert pay.json()["status"] == "paid"

    cancel = client.post(f"/api/orders/{order['id']}/cancel/")
    assert cancel.status_code == 200
    assert cancel.json()["refund"] == 2400.0

    flight.refresh_from_db()
    assert flight.seats == 10

    again = client.post(f"/api/orders/{order['id']}/cancel/")
    assert again.status_code == 400
    assert again.json()["error"] == "order already cancelled"


def test_unknown_order_returns_404(client, user):
    client.force_login(user)

    resp = client.post("/api/orders/99999/pay/")

    assert resp.status_code == 404
    assert resp.json()["error"] == "order not found"


def test_order_list_returns_only_own_orders(client, user, flight, post_json):
    client.force_login(user)
    post_json("/api/orders/", {"flight_code": "CZ100", "seats": 1})

    other = get_user_model().objects.create_user(username="other", password="testpass123")
    client.force_login(other)
    other_order = post_json("/api/orders/", {"flight_code": "CZ100", "seats": 1}).json()

    resp = client.get("/api/orders/")
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == other_order["id"]
    assert items[0]["flight_code"] == "CZ100"


def test_cannot_pay_other_users_order_via_api(client, user, flight, post_json):
    client.force_login(user)
    order = post_json("/api/orders/", {"flight_code": "CZ100", "seats": 1}).json()

    other = get_user_model().objects.create_user(username="other", password="testpass123")
    client.force_login(other)
    resp = client.post(f"/api/orders/{order['id']}/pay/")

    assert resp.status_code == 404
    assert resp.json()["error"] == "order not found"
    assert Order.objects.get(pk=order["id"]).status == Order.Status.HELD
