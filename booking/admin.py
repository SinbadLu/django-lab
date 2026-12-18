# -*- coding: utf-8 -*-
"""Django 后台（/admin/）里注册业务模型，登录后能看到并管理航班和订单。"""
from django.contrib import admin

from .models import Flight, Order


@admin.register(Flight)
class FlightAdmin(admin.ModelAdmin):
    # 后台列表页显示的列
    list_display = ("code", "origin", "destination", "departure", "price", "seats")
    search_fields = ("code", "origin", "destination")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "flight", "seats", "seat_numbers", "status", "amount", "created_at")
    list_filter = ("status",)
    search_fields = ("user__username", "flight__code")
