# -*- coding: utf-8 -*-
"""自定义用户模型：在 Django 自带 AbstractUser 基础上加一个手机号字段。"""
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    phone = models.CharField("手机号", max_length=20, blank=True)
