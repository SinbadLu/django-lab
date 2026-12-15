# -*- coding: utf-8 -*-
"""账号测试：注册、登录、退出。"""
import pytest
from django.contrib.auth import get_user_model

User = get_user_model()
PASSWORD = "StrongPass123"


def test_register_creates_custom_user_with_phone(client, db):
    resp = client.post("/accounts/register/", {
        "username": "alice",
        "phone": "13800000000",
        "password1": PASSWORD,
        "password2": PASSWORD,
    })

    assert resp.status_code == 302
    user = User.objects.get(username="alice")
    assert user.phone == "13800000000"          # 自定义字段
    assert user.check_password(PASSWORD)


def test_register_rejects_mismatched_passwords(client, db):
    resp = client.post("/accounts/register/", {
        "username": "alice",
        "phone": "",
        "password1": PASSWORD,
        "password2": "another-password",
    })

    assert resp.status_code == 200             # 表单校验失败，留在注册页
    assert not User.objects.filter(username="alice").exists()


def test_login_and_logout(client, db):
    User.objects.create_user(username="bob", password=PASSWORD)

    resp = client.post("/accounts/login/", {"username": "bob", "password": PASSWORD})
    assert resp.status_code == 302
    assert resp.url == "/ui/"                   # 登录后跳 LOGIN_REDIRECT_URL
    assert client.session.get("_auth_user_id")

    resp = client.post("/accounts/logout/")
    assert resp.status_code == 302
    assert not client.session.get("_auth_user_id")


def test_login_with_wrong_password(client, db):
    User.objects.create_user(username="bob", password=PASSWORD)

    resp = client.post("/accounts/login/", {"username": "bob", "password": "wrong-password"})

    assert resp.status_code == 200             # 登录失败留在登录页
    assert not client.session.get("_auth_user_id")
