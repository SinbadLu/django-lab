# -*- coding: utf-8 -*-
"""booking 应用的接口路由（挂在 /api/ 下）。"""
from django.urls import path

from . import views

urlpatterns = [
    # ping/  -> /api/ping/         （health check）
    path("ping/", views.ping, name="ping"),
    # flights/ -> /api/flights/     （查询列表，GET）
    path("flights/", views.flight_list, name="flight-list"),
    # 座位图：/api/flights/CZ100/seats/ -> 总座位数、可选座位、已被占的座位
    path("flights/<str:code>/seats/", views.flight_seats, name="flight-seats"),
    # <str:code> 是路径参数：/api/flights/CZ100/ 会把 "CZ100" 传给视图的 code 参数
    path("flights/<str:code>/", views.flight_detail, name="flight-detail"),
    # 同一个地址 /api/orders/：GET 查我的订单，POST 下单 —— 视图里按 request.method 区分
    path("orders/", views.orders, name="orders"),
    # <int:order_id> 只匹配整数，并自动转成 int 传给视图
    path("orders/<int:order_id>/pay/", views.pay_order, name="order-pay"),
    path("orders/<int:order_id>/cancel/", views.cancel_order, name="order-cancel"),
]
