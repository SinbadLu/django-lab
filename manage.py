#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Django 命令行入口。用法：
    python manage.py check            # 检查项目配置
    python manage.py migrate          # 应用数据库迁移
    python manage.py runserver        # 启动开发服务器
"""
import os
import sys


def main():
    # 告诉 Django 用哪个配置文件（flight_site/settings.py）。
    # setdefault 表示：如果环境变量里已经指定了就不覆盖。
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'flight_site.settings')
    try:
        # 延迟导入：只有真正执行命令时才 import Django
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    # sys.argv 是命令行参数：execute_from_command_line 按第一个参数（check/migrate/...）执行
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
