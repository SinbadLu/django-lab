# -*- coding: utf-8 -*-
"""
接口测试：用 api_client 夹具（Django test Client 的封装）发请求。

用例只需要写业务动作，比如 api_client.create_order("CZ100", 2)；
URL、JSON 序列化、登录都在 BookingApiClient 里封装好了。
数据驱动那组用例在 test_data_driven.py（数据在 test_data/order_cases.yaml）。
"""
from django.contrib.auth import get_user_model

from booking.models import Order


# ---------- 公开接口 ----------
def test_list_flights_is_public(api_client, flight, make_flight):
    make_flight("MU200", seats=1)

    resp = api_client.get_flights("广州", "北京")

    assert resp.status_code == 200
    data = resp.json()
    assert {item["code"] for item in data["items"]} == {"CZ100", "MU200"}

    item = data["items"][0]
    for field in ("id", "code", "origin", "destination", "departure", "price", "seats"):
        assert field in item


def test_list_flights_hides_sold_out(api_client, make_flight):
    make_flight("CA300", seats=0)

    resp = api_client.get_flights("广州", "北京")

    assert resp.json()["items"] == []


def test_list_flights_missing_params_returns_400(api_client):
    # 不传 origin/destination：api_client 会发一个不带查询串的请求
    resp = api_client.get_flights()

    assert resp.status_code == 400
    assert "origin" in resp.json()["error"]


def test_flight_detail(api_client, flight):
    assert api_client.get_flight("CZ100").json()["code"] == "CZ100"

    resp = api_client.get_flight("XX999")
    assert resp.status_code == 404
    assert resp.json()["error"] == "flight not found"


# ---------- 登录校验 ----------
def test_create_order_requires_login(api_client, flight):
    # 没调用 api_client.login(user)：订单接口返回 401
    resp = api_client.create_order("CZ100", 2)

    assert resp.status_code == 401
    assert Order.objects.count() == 0


# ---------- 下单 ----------
def test_create_order_returns_201_and_uses_seats(api_client, user, flight):
    api_client.login(user)

    resp = api_client.create_order("CZ100", 2)

    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "held"
    assert body["amount"] == 2400.0

    # 数据库副作用：库存减少、订单归属当前用户
    flight.refresh_from_db()
    assert flight.seats == 8
    assert Order.objects.get(pk=body["id"]).user == user


def test_create_order_rejects_bad_payload(api_client, user, make_flight):
    make_flight("MU200", seats=1)
    api_client.login(user)

    # 类型不对：seats 传成字符串
    resp = api_client.create_order("MU200", "2")
    assert resp.status_code == 400

    # 业务规则不满足：超卖
    resp = api_client.create_order("MU200", 2)
    assert resp.status_code == 400
    assert resp.json()["error"] == "not enough seats"

    assert Order.objects.count() == 0


def test_invalid_json_returns_400(api_client, user):
    api_client.login(user)

    resp = api_client.create_order_raw("not-json")

    assert resp.status_code == 400
    assert resp.json()["error"] == "invalid JSON body"

    # JSON 合法但不是对象（比如数组）也应按非法请求体处理
    resp = api_client.create_order_raw('["CZ100", 2]')

    assert resp.status_code == 400
    assert resp.json()["error"] == "invalid JSON body"


# ---------- 支付 / 退票 / 订单列表 ----------
def test_pay_then_cancel_flow(api_client, user, flight):
    api_client.login(user)
    order = api_client.create_order("CZ100", 2).json()

    pay = api_client.pay_order(order["id"])
    assert pay.status_code == 200
    assert pay.json()["status"] == "paid"

    cancel = api_client.cancel_order(order["id"])
    assert cancel.status_code == 200
    assert cancel.json()["refund"] == 2400.0

    flight.refresh_from_db()
    assert flight.seats == 10

    again = api_client.cancel_order(order["id"])
    assert again.status_code == 400
    assert again.json()["error"] == "order already cancelled"


def test_unknown_order_returns_404(api_client, user):
    api_client.login(user)

    resp = api_client.pay_order(99999)

    assert resp.status_code == 404
    assert resp.json()["error"] == "order not found"


def test_order_list_returns_only_own_orders(api_client, user, flight):
    api_client.login(user)
    api_client.create_order("CZ100", 1)

    other = get_user_model().objects.create_user(username="other", password="testpass123")
    api_client.login(other)
    other_order = api_client.create_order("CZ100", 1).json()

    resp = api_client.list_orders()
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == other_order["id"]
    assert items[0]["flight_code"] == "CZ100"


def test_cannot_pay_other_users_order_via_api(api_client, user, flight):
    api_client.login(user)
    order = api_client.create_order("CZ100", 1).json()

    other = get_user_model().objects.create_user(username="other", password="testpass123")
    api_client.login(other)
    resp = api_client.pay_order(order["id"])

    assert resp.status_code == 404
    assert resp.json()["error"] == "order not found"
    assert Order.objects.get(pk=order["id"]).status == Order.Status.HELD


# ---------- 在线选座 / 新增鉴权场景 ----------
def test_order_endpoints_require_login(api_client, user, flight):
    # 先用登录态创建一笔订单，再退出：列表/支付/退票都必须重新登录才能访问
    api_client.login(user)
    order = api_client.create_order("CZ100", 1).json()
    api_client.logout()

    assert api_client.list_orders().status_code == 401
    assert api_client.pay_order(order["id"]).status_code == 401
    assert api_client.cancel_order(order["id"]).status_code == 401

    # 未授权的请求不能产生副作用：订单还是 held，库存还是 9
    flight.refresh_from_db()
    assert flight.seats == 9
    assert Order.objects.get(pk=order["id"]).status == Order.Status.HELD


def test_seat_map_and_selected_seats(api_client, user, flight):
    # 座位图是公开接口；不存在的航班返回 404
    unknown = api_client.get_seat_map("XX999")
    assert unknown.status_code == 404
    assert unknown.json()["error"] == "flight not found"

    api_client.login(user)
    resp = api_client.create_order("CZ100", 2, seat_numbers=["1C", "2A"])
    assert resp.status_code == 201
    assert resp.json()["seat_numbers"] == ["1C", "2A"]

    seat_map = api_client.get_seat_map("CZ100")
    assert seat_map.status_code == 200
    data = seat_map.json()
    assert data["capacity"] == 10
    assert data["remaining"] == 8
    assert data["taken_seats"] == ["1C", "2A"]
    assert "1C" not in data["available_seats"]

    flight.refresh_from_db()
    assert flight.seats == 8


def test_create_order_rejects_conflicting_seat(api_client, user, flight):
    api_client.login(user)
    assert api_client.create_order("CZ100", 1, seat_numbers=["1A"]).status_code == 201

    # 同一座位被第二个订单选中 -> 业务规则拒绝，且不产生第二笔订单
    resp = api_client.create_order("CZ100", 1, seat_numbers=["1A"])

    assert resp.status_code == 400
    assert resp.json()["error"] == "seat already taken: 1A"
    assert Order.objects.count() == 1
    flight.refresh_from_db()
    assert flight.seats == 9


def test_cancel_other_users_order_is_404_via_api(api_client, user, flight):
    api_client.login(user)
    order = api_client.create_order("CZ100", 1).json()

    other = get_user_model().objects.create_user(username="other2", password="testpass123")
    api_client.login(other)
    resp = api_client.cancel_order(order["id"])

    assert resp.status_code == 404
    assert resp.json()["error"] == "order not found"
    assert Order.objects.get(pk=order["id"]).status == Order.Status.HELD
    flight.refresh_from_db()
    assert flight.seats == 9
