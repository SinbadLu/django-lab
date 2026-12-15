# -*- coding: utf-8 -*-
"""
booking 应用自己的路由表（URL -> 视图函数）。

最终在 flight_site/urls.py 里用 include("booking.urls") 挂到 /api/ 前缀下，
所以这里的 "flights/" 实际地址是 /api/flights/。

path() 的写法：
  path("flights/", views.flight_list)              固定路径
  path("flights/<str:code>/", views.flight_detail)  <str:code> 是路径参数：
                                                  会把 URL 里的这段当字符串传给视图的 code 参数
  path("orders/<int:order_id>/pay/", ...)           <int:order_id> 只匹配整数并转成 int
"""
from django.urls import path

from . import views

urlpatterns = [
    path("ping/", views.ping, name="ping"),
    path("flights/", views.flight_list, name="flight-list"),
    path("flights/<str:code>/", views.flight_detail, name="flight-detail"),
    path("orders/", views.create_order, name="order-create"),
    path("orders/<int:order_id>/pay/", views.pay_order, name="order-pay"),
    path("orders/<int:order_id>/cancel/", views.cancel_order, name="order-cancel"),
]
