# -*- coding: utf-8 -*-
"""
性能/负载测试：用 Locust 模拟很多并发用户反复访问 Django API。

用法（在 django-lab 目录下，先保证 runserver 在跑，并执行过 seed_demo_data.py）：

    无界面压测 20 秒，20 个并发用户：
        ..\\venv\\Scripts\\python.exe -m locust -f perf/locustfile.py --headless -u 20 -r 5 -t 20s --host http://127.0.0.1:8000

    图形界面：
        ..\\venv\\Scripts\\python.exe -m locust -f perf/locustfile.py --host http://127.0.0.1:8000
        然后浏览器打开 http://localhost:8089

SQLite 与 MySQL 的对比结果和失败原因见 perf/RESULTS.md。
"""
from locust import HttpUser, between, task


class BookingUser(HttpUser):
    """一个“虚拟用户”：会按 wait_time 间隔反复执行下面的 @task。"""

    # 每个虚拟用户每次任务之间随机等 1~3 秒（模拟真实用户的思考时间）
    wait_time = between(1, 3)

    def on_start(self):
        # 下单/支付/退票接口要求登录。这里先走网页表单登录（拿到 session cookie），
        # 再给后续 POST 请求带上 X-CSRFToken —— 模拟真实浏览器用户。
        # 为什么不一直用 Basic Auth？那种方式每个请求都要做一次密码校验（PBKDF2 很慢），
        # 会把响应时间拉高到几百毫秒，测出来的不是接口本身的性能。
        # demo 账号由 seed_demo_data.py 创建，密码 demo12345。
        self.client.get("/accounts/login/")
        csrf = self.client.cookies.get("csrftoken")
        self.client.post(
            "/accounts/login/",
            data={"username": "demo", "password": "demo12345", "csrfmiddlewaretoken": csrf},
            headers={"Referer": f"{self.host}/accounts/login/"},
        )
        token = self.client.cookies.get("csrftoken")
        if token:
            self.client.headers.update({"X-CSRFToken": token})

    @task(4)
    def search_flights(self):
        """权重 4：最常见的操作是查询航班（只读，不会改数据）。"""
        # catch_response=True：自己拿到响应后决定它算成功还是失败（这里还检查了返回内容）
        with self.client.get(
            "/api/flights/",
            params={"origin": "广州", "destination": "北京"},
            catch_response=True,
            name="查询航班",
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"状态码 {resp.status_code}")
            elif len(resp.json().get("items", [])) < 1:
                resp.failure("查询结果为空")

    @task(1)
    def ping(self):
        """权重 1：最简单的健康检查，给压测结果一个基线。"""
        self.client.get("/api/ping/", name="ping")

    @task(2)
    def book_pay_cancel(self):
        """权重 2：完整写流程——下单 → 支付 → 退票（下单后要把座位还回去）。"""
        with self.client.post(
            "/api/orders/",
            json={"flight_code": "PERF1", "seats": 1},
            catch_response=True,
            name="下单",
        ) as resp:
            if resp.status_code != 201:
                resp.failure(f"下单失败：{resp.status_code}")
                return
            order_id = resp.json()["id"]

        # Locust 默认会把 4xx/5xx 记为失败，所以这两句不用手动判断
        self.client.post(f"/api/orders/{order_id}/pay/", name="支付")
        self.client.post(f"/api/orders/{order_id}/cancel/", name="退票")
