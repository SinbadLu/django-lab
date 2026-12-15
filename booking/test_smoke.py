# -*- coding: utf-8 -*-
"""冒烟测试：确认 Django 项目加载正常、能通过测试客户端访问接口。"""
from django.apps import apps
from django.conf import settings


def test_project_is_configured():
    """不需要数据库：只检查配置和已注册的应用。"""
    assert settings.ROOT_URLCONF == "flight_site.urls"
    # apps 是 Django 的应用注册表，用来查某个 app 有没有装进 INSTALLED_APPS
    assert apps.is_installed("booking")
    assert apps.is_installed("accounts")
    assert apps.is_installed("rest_framework")


def test_ping_endpoint(client):
    """client 夹具来自 pytest-django：不用真的启动服务器，直接模拟一次请求。"""
    resp = client.get("/api/ping/")

    assert resp.status_code == 200
    # resp.json() 把响应体解析成 Python 字典，方便直接断言
    assert resp.json() == {"status": "ok"}
