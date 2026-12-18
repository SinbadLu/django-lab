# -*- coding: utf-8 -*-
"""
自定义用户模型。

Django 的 AbstractUser 已经提供了用户系统需要的字段和行为：
  username、password（加密存储）、email、is_active、is_staff、is_superuser、
  以及登录/权限相关的方法。
这里只额外加一个 phone 字段——这就是简历里说的「定制用户模型」。

关键配套配置在 flight_site/settings.py：
  AUTH_USER_MODEL = 'accounts.User'
所有外键想引用用户时，要用 settings.AUTH_USER_MODEL（或 get_user_model()），不要直接 import User，
这样 Django 才能正确使用我们定制的这个模型。改完模型要执行 makemigrations + migrate。
"""
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    # 手机号既可以在注册时填写，也可以作为登录账号（见 accounts/backends.py）。
    # unique=True 保证一个手机号只能绑定一个用户；blank=True 允许老数据/后台账号没有手机号。
    # 数据库里允许 NULL：NULL 不参与唯一约束，所以多个“没有手机号”的用户不会互相冲突。
    # 表单层（RegisterForm）会把空字符串转成 None，避免 "" 和 "" 相撞。
    phone = models.CharField("手机号", max_length=20, blank=True, null=True, unique=True)
