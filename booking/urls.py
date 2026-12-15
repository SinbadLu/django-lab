# -*- coding: utf-8 -*-
"""booking 应用的接口路由（挂在 /api/ 下）。"""
from django.urls import path

from . import views

urlpatterns = [
    path("ping/", views.ping, name="ping"),
    path("flights/", views.flight_list, name="flight-list"),
    path("flights/<str:code>/", views.flight_detail, name="flight-detail"),
    # 同一个地址：GET 查我的订单，POST 下单
    path("orders/", views.orders, name="orders"),
    path("orders/<int:order_id>/pay/", views.pay_order, name="order-pay"),
    path("orders/<int:order_id>/cancel/", views.cancel_order, name="order-cancel"),
]
