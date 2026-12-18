# -*- coding: utf-8 -*-
"""机票预订页面（UI）的路由（挂到 /ui/ 下）。"""
from django.urls import path

from . import views

urlpatterns = [
    path("", views.ui_page, name="ui-page"),
]
