# -*- coding: utf-8 -*-
"""
自定义认证后端：支持「用户名或手机号 + 密码」登录。

Django 默认的 ModelBackend 只看 username。我们把 phone 作为登录标识后，
网页登录（AuthenticationForm）和 DRF 的 Basic Auth 都会走 authenticate()，
所以只要在这里统一兼容，两种入口都能用手机号登录。

匹配顺序：先按 username 精确匹配，再按 phone 匹配，避免某个用户的
username 恰好等于另一个用户手机号时出现 MultipleObjectsReturned。
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class PhoneOrUsernameBackend(ModelBackend):
    """用户名或手机号都能登录；密码校验/权限方法复用 ModelBackend。"""

    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        if username is None:
            username = kwargs.get(UserModel.USERNAME_FIELD)
        if username is None or password is None:
            return None

        try:
            user = UserModel._default_manager.get(username=username)
        except UserModel.DoesNotExist:
            try:
                user = UserModel._default_manager.get(phone=username)
            except UserModel.DoesNotExist:
                # 跑一次哈希校验，避免通过响应时间探测账号是否存在（时序攻击）
                UserModel().set_password(password)
                return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
