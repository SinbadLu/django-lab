# -*- coding: utf-8 -*-
"""Django 后台（/admin/）里展示自定义用户模型，并加上 phone 字段。"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    # 在原有的用户编辑页后面追加“手机号”字段
    fieldsets = UserAdmin.fieldsets + (("额外信息", {"fields": ("phone",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("额外信息", {"fields": ("phone",)}),)
    list_display = ("username", "phone", "is_staff", "is_superuser")
