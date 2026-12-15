# -*- coding: utf-8 -*-
"""
账号测试：注册、登录、退出。

用到的夹具：
  client —— Django 测试客户端，在进程内模拟浏览器发请求，不用真的起服务
  db     —— pytest-django 夹具，表示这条用例可以读写数据库（跑完自动回滚）
"""
import pytest
from django.contrib.auth import get_user_model

# get_user_model() 会返回 settings.AUTH_USER_MODEL 指定的那个自定义用户模型（accounts.User）
User = get_user_model()
PASSWORD = "StrongPass123"


def test_register_creates_custom_user_with_phone(client, db):
    # 模拟填写并提交注册表单：字段名要跟 RegisterForm 里的一致
    resp = client.post("/accounts/register/", {
        "username": "alice",
        "phone": "13800000000",
        "password1": PASSWORD,
        "password2": PASSWORD,
    })

    # 注册成功：CreateView 保存用户后 302 跳到登录页
    assert resp.status_code == 302
    # 数据库里真的有了这个用户，且自定义的 phone 字段被保存
    user = User.objects.get(username="alice")
    assert user.phone == "13800000000"
    # 密码不能明文存：check_password 会用同样的哈希算法校验
    assert user.check_password(PASSWORD)


def test_register_rejects_mismatched_passwords(client, db):
    # 两次密码不一致：表单校验失败，状态码 200（留在注册页显示错误）
    resp = client.post("/accounts/register/", {
        "username": "alice",
        "phone": "",
        "password1": PASSWORD,
        "password2": "another-password",
    })

    assert resp.status_code == 200
    assert not User.objects.filter(username="alice").exists()   # 没创建用户


def test_login_and_logout(client, db):
    # 直接 ORM 造用户（create_user 会自动把密码哈希）
    User.objects.create_user(username="bob", password=PASSWORD)

    # 提交登录表单：登录成功会写 session，并 302 跳到 LOGIN_REDIRECT_URL = /ui/
    resp = client.post("/accounts/login/", {"username": "bob", "password": PASSWORD})
    assert resp.status_code == 302
    assert resp.url == "/ui/"
    # session 里有 _auth_user_id 就说明当前会话已登录
    assert client.session.get("_auth_user_id")

    # 退出：LogoutView 只接受 POST，清掉 session 后 302
    resp = client.post("/accounts/logout/")
    assert resp.status_code == 302
    assert not client.session.get("_auth_user_id")


def test_login_with_wrong_password(client, db):
    User.objects.create_user(username="bob", password=PASSWORD)

    resp = client.post("/accounts/login/", {"username": "bob", "password": "wrong-password"})

    # 密码错误：表单校验失败，重新显示登录页（200），没有写 session
    assert resp.status_code == 200
    assert not client.session.get("_auth_user_id")
