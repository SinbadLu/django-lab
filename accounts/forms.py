# -*- coding: utf-8 -*-
"""账号相关表单：注册表单 + 登录表单。"""
from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import User


class RegisterForm(UserCreationForm):
    # UserCreationForm 自带 username、password1、password2；这里加上自定义的 phone 字段。
    # 注册时手机号必填，并且要保证唯一（一个手机号只能注册一个账号）。
    phone = forms.CharField(label="手机号", max_length=20, required=True)

    class Meta:
        model = User
        # 只有写进 fields 的字段才会出现在表单并参与校验/保存
        # password1、password2 是 UserCreationForm 内置的两个密码输入框（输入 + 确认）
        fields = ("username", "phone", "password1", "password2")

    def clean_phone(self):
        phone = (self.cleaned_data.get("phone") or "").strip()
        if User.objects.filter(phone=phone).exists():
            raise forms.ValidationError("该手机号已注册")
        return phone


class AppAuthenticationForm(AuthenticationForm):
    """登录表单：把用户名字段的提示改成「用户名或手机号」。"""

    username = forms.CharField(
        label="用户名或手机号",
        widget=forms.TextInput(attrs={"autofocus": True}),
    )
