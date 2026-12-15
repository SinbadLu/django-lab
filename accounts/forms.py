# -*- coding: utf-8 -*-
"""注册表单：Django 自带的 UserCreationForm 会校验两次密码一致和密码强度。"""
from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


class RegisterForm(UserCreationForm):
    phone = forms.CharField(label="手机号", max_length=20, required=False)

    class Meta:
        model = User
        fields = ("username", "phone", "password1", "password2")
