# -*- coding: utf-8 -*-
"""
接口客户端封装（API Client）。

为什么要有它？
  直接在测试里写 client.get("/api/flights/", {...})、json.dumps(...)、client.post(...) 重复且难维护。
  这里把「URL、请求格式、认证」这些细节收进一个类，测试用例只写业务动作：
      api_client.login(user)
      api_client.create_order("CZ100", 2)
      api_client.pay_order(order_id)

以后接口地址/字段变了，只改这个文件，测试用例不用动。
底层用的是 Django test Client（进程内模拟请求），所以不需要真的启动服务器。
"""
import json


class BookingApiClient:
    def __init__(self, client):
        # client 是 pytest-django 提供的 Django 测试客户端
        self.client = client

    # ---------- 认证 ----------
    def login(self, user):
        """模拟已登录用户（写 session，不经过登录表单，速度快，适合接口测试）。"""
        self.client.force_login(user)
        return self

    def logout(self):
        self.client.logout()
        return self

    # ---------- 航班 ----------
    def get_flights(self, origin=None, destination=None):
        """GET /api/flights/；不传参数就不带查询串（用来测缺少参数的 400 情况）。"""
        params = {}
        if origin is not None:
            params["origin"] = origin
        if destination is not None:
            params["destination"] = destination
        return self.client.get("/api/flights/", params)

    def get_flight(self, code):
        return self.client.get(f"/api/flights/{code}/")

    def get_seat_map(self, code):
        """GET /api/flights/<code>/seats/ —— 座位图。"""
        return self.client.get(f"/api/flights/{code}/seats/")

    # ---------- 订单 ----------
    def create_order(self, flight_code, seats, seat_numbers=None):
        """POST /api/orders/，请求体为 JSON；seat_numbers 不传则后端自动分配座位。"""
        payload = {"flight_code": flight_code, "seats": seats}
        if seat_numbers is not None:
            payload["seat_numbers"] = seat_numbers
        return self._post_json("/api/orders/", payload)

    def create_order_raw(self, body):
        """发送原始请求体（用来测试非法 JSON 的情况）。"""
        return self.client.post("/api/orders/", data=body, content_type="application/json")

    def list_orders(self):
        """GET /api/orders/ —— 当前登录用户自己的订单列表。"""
        return self.client.get("/api/orders/")

    def pay_order(self, order_id):
        return self.client.post(f"/api/orders/{order_id}/pay/")

    def cancel_order(self, order_id):
        return self.client.post(f"/api/orders/{order_id}/cancel/")

    # ---------- 内部小工具 ----------
    def _post_json(self, url, payload):
        # 统一把字典序列化成 JSON，并设置 Content-Type；DRF 才会按 JSON 解析
        return self.client.post(url, data=json.dumps(payload), content_type="application/json")
