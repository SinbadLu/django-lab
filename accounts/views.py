# -*- coding: utf-8 -*-
"""用户认证页面：注册、登录（登录/退出直接用 Django 自带的视图）。"""
from django.contrib.auth.views import LoginView
from django.urls import reverse_lazy
from django.views.generic import CreateView

from .forms import RegisterForm


class RegisterView(CreateView):
    """GET 显示注册表单；POST 校验通过后创建用户，再跳到登录页。"""

    form_class = RegisterForm
    template_name = "accounts/register.html"
    success_url = reverse_lazy("login")


class AppLoginView(LoginView):
    """自带 LoginView：校验用户名密码 -> 写 session -> 跳 LOGIN_REDIRECT_URL。"""

    template_name = "accounts/login.html"
    redirect_authenticated_user = True
