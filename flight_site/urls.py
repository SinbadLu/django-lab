# -*- coding: utf-8 -*-
"""
项目总路由：把所有地址分发给对应的应用。

Django 收到请求后，按 urlpatterns 从上到下匹配：
  admin/            -> Django 自带后台
  api/ 开头          -> 交给 booking 应用自己的 urls.py 继续匹配
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    # include("booking.urls")：把 /api/ 后面的部分交给 booking/urls.py 去匹配
    # 例如 /api/flights/ -> booking.urls 里的 "flights/"
    path('api/', include('booking.urls')),
    # 机票预订页面：/ui/（浏览器页面，也给 Playwright 自动化用）
    path('ui/', include('booking.ui_urls')),
    # 用户认证页面：/accounts/login/、/accounts/register/、/accounts/logout/
    path('accounts/', include('accounts.urls')),
]
