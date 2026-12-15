# -*- coding: utf-8 -*-
"""注册表单：Django 自带的 UserCreationForm 会校验两次密码一致和密码强度。"""
from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


class RegisterForm(UserCreationForm):
    # UserCreationForm 自带 username、password1、password2；这里加上自定义的 phone 字段
    phone = forms.CharField(label="手机号", max_length=20, required=False)

    class Meta:
        model = User
        # 只有写进 fields 的字段才会出现在表单并参与校验/保存
        # password1、password2 是 UserCreationForm 内置的两个密码输入框（输入 + 确认）
        fields = ("username", "phone", "password1", "password2")
