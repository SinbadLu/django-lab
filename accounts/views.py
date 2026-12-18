# -*- coding: utf-8 -*-
"""
用户认证页面：注册、登录（登录/退出直接用 Django 自带的视图）。

Django 自带视图帮我们做了大量工作：
  - LoginView：GET 显示登录表单；POST 校验用户名密码、写 session、跳转
  - LogoutView：清掉 session（Django 5+ 只接受 POST）
注册用 CreateView + 自定义的 RegisterForm。
"""
from django.contrib.auth.views import LoginView
from django.urls import reverse_lazy
from django.views.generic import CreateView

from .forms import AppAuthenticationForm, RegisterForm


class RegisterView(CreateView):
    """
    GET  -> 用 RegisterForm 渲染 accounts/register.html
    POST -> 用 RegisterForm 校验提交的数据；
            校验通过：form.save() 创建用户（密码会被哈希），然后 302 跳到 success_url
            校验失败：重新渲染注册页，页面上显示错误信息
    """

    form_class = RegisterForm
    template_name = "accounts/register.html"
    # reverse_lazy("login") 解析成 /accounts/login/；它指 urls.py 里 name="login" 的那条路由
    success_url = reverse_lazy("login")


class AppLoginView(LoginView):
    """登录页：校验用户名密码 -> 写 session -> 跳 LOGIN_REDIRECT_URL（/ui/）。"""

    template_name = "accounts/login.html"
    # 用户名或手机号都能登录（真正在 authenticate 里兼容，见 accounts/backends.py）
    authentication_form = AppAuthenticationForm
    # 已登录用户再访问登录页时，直接重定向到登录后的页面，不显示表单
    redirect_authenticated_user = True
