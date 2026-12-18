# -*- coding: utf-8 -*-
"""
页面对象（Page Object）——把 UI 测试里的「页面元素定位 + 操作」封装成类。

好处：
  - 测试用例只写业务动作：login.login(...)、flights.book("CZ100", seats=2)；
  - 页面结构/元素 id 变化时，只改这里，不改用例；
  - 定位统一用 data-testid，比文字、CSS 层级更稳定。
"""


class LoginPage:
    """登录页 /accounts/login/。"""

    def __init__(self, page):
        self.page = page

    def open(self, base_url):
        self.page.goto(f"{base_url}/accounts/login/")
        return self

    def login(self, username, password):
        # 输入框的 name 属性来自 Django 表单：username / password
        self.page.fill('input[name="username"]', username)
        self.page.fill('input[name="password"]', password)
        self.page.click('button[type="submit"]')
        # 登录成功会 302 到 /ui/，等地址变成 /ui/ 再继续
        self.page.wait_for_url("**/ui/")
        return self


class FlightsPage:
    """机票预订页 /ui/（登录后才能访问）。"""

    URL = "/ui/"

    def __init__(self, page):
        self.page = page

    # ---------- 元素 ----------
    @property
    def message(self):
        return self.page.get_by_test_id("message")

    @property
    def results(self):
        return self.page.get_by_test_id("results")

    @property
    def orders(self):
        return self.page.get_by_test_id("my-orders")

    def order_row(self, order_id):
        """按订单号找到「我的订单」里的那一行。"""
        return self.page.locator(f'[data-order-id="{order_id}"]')

    # ---------- 操作 ----------
    def open(self, base_url):
        self.page.goto(f"{base_url}{self.URL}")
        return self

    def search(self, origin=None, destination=None):
        """查询航班；传入出发地/目的地就顺便填进输入框。"""
        if origin is not None:
            self.page.get_by_test_id("origin").fill(origin)
        if destination is not None:
            self.page.get_by_test_id("destination").fill(destination)
        self.page.get_by_test_id("search").click()
        return self

    def book(self, code, seats=1):
        """快速下单：在指定航班那一行选票数，然后点“快速下单”（座位由后端自动分配）。"""
        self.page.get_by_test_id(f"seats-{code}").select_option(str(seats))
        self.page.get_by_test_id(f"book-{code}").click()
        return self

    # ---------- 在线选座 ----------
    @property
    def seat_panel(self):
        return self.page.get_by_test_id("seat-panel")

    def open_seat_selection(self, code):
        """点击航班行里的“选座”，等待座位图加载出来。"""
        self.page.get_by_test_id(f"seat-select-{code}").click()
        self.seat_panel.wait_for(state="visible")
        return self

    def select_seats(self, labels):
        """逐个点击可选座位；labels 是座位号列表，例如 ["1C", "1D"]。"""
        for label in labels:
            self.page.get_by_test_id(f"seat-{label}").click()
        return self

    def confirm_seat_selection(self):
        """点击“确认选座并下单”。"""
        self.page.get_by_test_id("confirm-seat-booking").click()
        return self

    def pay(self, order_id):
        self.page.get_by_test_id(f"pay-{order_id}").click()
        return self

    def cancel(self, order_id):
        self.page.get_by_test_id(f"cancel-{order_id}").click()
        return self
