# -*- coding: utf-8 -*-
"""
接口测试：用 Django 的 client 夹具发请求，验证状态码、JSON 响应和数据库副作用。

client 是“测试客户端”，在进程内模拟请求，不开真实服务器、不走网络，所以很快。
真正走网络的接口测试（用 requests）在 ../api-lab 里练过。
"""
from booking.models import Order


def test_list_flights(client, flight, make_flight):
    make_flight("MU200", seats=1)              # 再放一个航班；flight 夹具已经造了 CZ100

    # client.get(路径, 查询参数字典)：模拟 GET /api/flights/?origin=广州&destination=北京
    resp = client.get("/api/flights/", {"origin": "广州", "destination": "北京"})

    assert resp.status_code == 200
    data = resp.json()                         # 响应体解析成字典
    assert {item["code"] for item in data["items"]} == {"CZ100", "MU200"}

    # 校验列表项的字段结构齐全
    item = data["items"][0]
    for field in ("id", "code", "origin", "destination", "departure", "price", "seats"):
        assert field in item


def test_list_flights_hides_sold_out(client, make_flight):
    make_flight("CA300", seats=0)              # 座位为 0

    resp = client.get("/api/flights/", {"origin": "广州", "destination": "北京"})

    # 售罄的航班不应出现在查询结果里
    assert resp.json()["items"] == []


def test_list_flights_missing_params_returns_400(client):
    resp = client.get("/api/flights/")         # 没有 origin/destination

    assert resp.status_code == 400
    assert "origin" in resp.json()["error"]


def test_flight_detail(client, flight):
    assert client.get("/api/flights/CZ100/").json()["code"] == "CZ100"

    resp = client.get("/api/flights/XX999/")
    assert resp.status_code == 404
    assert resp.json()["error"] == "flight not found"


def test_create_order_returns_201_and_uses_seats(client, flight, post_json):
    # post_json 是 conftest 里的夹具：发送 JSON 格式的 POST 请求
    resp = post_json("/api/orders/", {"flight_code": "CZ100", "seats": 2})

    assert resp.status_code == 201             # 201 = Created
    body = resp.json()
    assert body["status"] == "held"
    assert body["amount"] == 2400.0

    # 副作用检查：接口调用成功后，库存真的被扣了
    flight.refresh_from_db()
    assert flight.seats == 8


def test_create_order_rejects_bad_payload(client, make_flight, post_json):
    make_flight("MU200", seats=1)

    # 类型不对：seats 应是整数，这里传字符串
    resp = post_json("/api/orders/", {"flight_code": "MU200", "seats": "2"})
    assert resp.status_code == 400

    # 业务规则不满足：MU200 只有 1 个座位，买 2 个超卖
    resp = post_json("/api/orders/", {"flight_code": "MU200", "seats": 2})
    assert resp.status_code == 400
    assert resp.json()["error"] == "not enough seats"

    # 失败不应产生订单
    assert Order.objects.count() == 0


def test_invalid_json_returns_400(client):
    # 直接发一段不是 JSON 的字符串
    resp = client.post("/api/orders/", data="not-json", content_type="application/json")

    assert resp.status_code == 400
    assert resp.json()["error"] == "invalid JSON body"


def test_pay_then_cancel_flow(client, flight, post_json):
    # 1. 下单
    order = post_json("/api/orders/", {"flight_code": "CZ100", "seats": 2}).json()

    # 2. 支付
    pay = client.post(f"/api/orders/{order['id']}/pay/")
    assert pay.status_code == 200
    assert pay.json()["status"] == "paid"

    # 3. 退票
    cancel = client.post(f"/api/orders/{order['id']}/cancel/")
    assert cancel.status_code == 200
    assert cancel.json()["refund"] == 2400.0

    # 4. 座位恢复
    flight.refresh_from_db()
    assert flight.seats == 10

    # 5. 重复退票应被拒绝
    again = client.post(f"/api/orders/{order['id']}/cancel/")
    assert again.status_code == 400
    assert again.json()["error"] == "order already cancelled"


def test_unknown_order_returns_404(client, db):
    # 这个用例没有 flight 夹具，所以要显式声明 db，否则访问数据库会被 pytest-django 拦住：
    # RuntimeError: Database access not allowed
    resp = client.post("/api/orders/99999/pay/")

    assert resp.status_code == 404
    assert resp.json()["error"] == "order not found"
