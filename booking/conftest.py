# -*- coding: utf-8 -*-
"""
测试夹具（fixtures）——给 booking/ 下的测试共用。

pytest 会自动加载 conftest.py；测试函数或别的夹具只要把夹具名写进参数，就能拿到它的返回值。
"""
import json
import os
from datetime import timedelta
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from booking.models import Flight

# 本机练习：浏览器放在 django-lab/ms-playwright（已写进 .gitignore，不会提交）
# CI 上没有这个目录，就不设变量，让 Playwright 用自己默认的浏览器安装位置
_browsers = Path(__file__).resolve().parents[1] / "ms-playwright"
if _browsers.is_dir():
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(_browsers))
# pytest-playwright 的同步 API 会在主线程里维持一个事件循环，
# Django 检测到"在异步上下文里调同步 ORM"就会拒绝；这个变量让 Django 允许（官方文档给 Jupyter/脚本场景的开关）
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")


@pytest.fixture
def make_flight(db):
    """
    工厂夹具：返回一个“造航班的函数”，测试里可以按需造不同航班。

    参数里的 db 是 pytest-django 提供的夹具：声明它表示这个夹具要用数据库。
    pytest 会为每条用例开一个事务，用例结束自动回滚，所以用例之间互不影响。
    """
    def _make(code="CZ100", seats=10, origin="广州", destination="北京", departure=None, price="1200.00"):
        # Flight.objects.create(...) 会 INSERT 一行到数据库，并返回对应对象
        return Flight.objects.create(
            code=code,
            origin=origin,
            destination=destination,
            departure=departure or (timezone.now() + timedelta(days=3)),
            price=price,          # 传字符串也可以，Django 会转成 Decimal 存库
            seats=seats,
        )

    return _make


@pytest.fixture
def flight(make_flight):
    """默认航班：CZ100，10 个座位，3 天后起飞。它依赖 make_flight，pytest 会先准备好工厂。"""
    return make_flight()


@pytest.fixture
def user(db):
    """测试用户：注册/登录流程另有测试，业务和接口测试直接用 ORM 造一个。"""
    return get_user_model().objects.create_user(username="tester", password="testpass123")


@pytest.fixture
def post_json(client):
    """
    发 JSON POST 请求的小工具。

    Django 测试客户端 client 默认把 data 当表单提交（application/x-www-form-urlencoded），
    而我们的接口接收 JSON，所以这里统一用 json.dumps + application/json。
    （client 本身是 pytest-django 提供的内置夹具，不需要在这里定义。）
    """
    def _post(url, payload):
        return client.post(url, data=json.dumps(payload), content_type="application/json")

    return _post
