# -*- coding: utf-8 -*-
"""账号相关路由，挂在 /accounts/ 下。"""
from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.RegisterView.as_view(), name="register"),
    path("login/", views.AppLoginView.as_view(), name="login"),
    # Django 5+ 的 LogoutView 只接受 POST，所以页面上的“退出”是一个 POST 表单
    # （GET 退出容易被第三方页面用图片/链接触发，所以 Django 禁用了）
    path("logout/", LogoutView.as_view(), name="logout"),
]
