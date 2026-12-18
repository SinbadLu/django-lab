# -*- coding: utf-8 -*-
"""
Django 项目的总配置文件（由 startproject 自动生成，之后按需修改）。

manage.py 和 pytest 都通过 DJANGO_SETTINGS_MODULE = "flight_site.settings" 找到这里。
下面只加了中文注释，配置值保持生成时的样子（仅改了 ALLOWED_HOSTS/应用/语言/时区）。
"""
import os
from pathlib import Path

# BASE_DIR = 项目根目录（manage.py 所在的那个目录）
BASE_DIR = Path(__file__).resolve().parent.parent


# ---------- 安全与调试 ----------
# 生产环境要换成随机密钥并保密，这里只是开发用
SECRET_KEY = 'django-insecure-x7k4b_p$l@2m(yhr*%h)4bz(yenjmk%)%+zmcej!ri(r(i@brf'

# DEBUG=True 时出错会把详细堆栈显示在页面上；生产环境必须 False
DEBUG = True

# 允许访问本站的域名/主机名；测试客户端会用 "testserver"，所以要放行
ALLOWED_HOSTS = ['127.0.0.1', 'localhost', 'testserver']


# ---------- 应用注册 ----------
# INSTALLED_APPS：告诉 Django 启用了哪些应用；
# 每个应用里的 models.py 会被自动发现并生成数据库表
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # 第三方
    'rest_framework',
    # 自己的应用
    'accounts',
    'booking',
]


# ---------- 中间件 ----------
# 请求进来时按顺序从上往下经过，响应返回时反过来
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',          # CSRF 校验
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# 总路由表的位置：flight_site/urls.py
ROOT_URLCONF = 'flight_site.urls'

# 自定义用户模型：accounts.User 继承 AbstractUser 并加了 phone 字段
AUTH_USER_MODEL = 'accounts.User'

# 主键用 BigAutoField（与迁移文件一致；Django 5.2 默认是 AutoField，需显式配置）
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# 认证后端：用户名或手机号都能登录（DRF 的 Basic Auth 也会走这里）
AUTHENTICATION_BACKENDS = [
    'accounts.backends.PhoneOrUsernameBackend',
]

# 登录相关：未登录访问受保护页面会跳到 LOGIN_URL；登录/退出成功后跳回这些地址
LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = '/ui/'
LOGOUT_REDIRECT_URL = '/accounts/login/'

# Django REST Framework 全局配置
REST_FRAMEWORK = {
    # 认证方式：Basic（Apifox / Locust 用账号密码，最简单）+ Session（网页登录）
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.BasicAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    # 默认允许匿名访问；需要登录的接口在视图上单独声明 IsAuthenticated
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.AllowAny',
    ],
}

# 模板引擎配置：登录/注册页和 /ui/ 的机票预订页面都从这里渲染
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# WSGI 入口（部署时用；本地开发用 runserver）
WSGI_APPLICATION = 'flight_site.wsgi.application'


# ---------- 数据库 ----------
# 本地想用 MySQL：把 django-lab/.env.example 复制成 .env 并填好连接信息（.env 已被 gitignore）。
# 没有 .env / 没有 DB_NAME 时退回 SQLite：CI 的 SQLite 任务就是这种模式。
# CI 的 MySQL 任务会通过环境变量注入 DB_NAME 等配置，从而覆盖 .env 的默认值。
_env_file = BASE_DIR / '.env'
if _env_file.exists():
    for _line in _env_file.read_text(encoding='utf-8').splitlines():
        _line = _line.strip()
        if _line and not _line.startswith('#') and '=' in _line:
            _key, _value = _line.split('=', 1)
            os.environ.setdefault(_key.strip(), _value.strip())

# 本地也可以用 DB_ENGINE=sqlite 强制走 SQLite（即使 .env 里配置了 MySQL），方便两套数据库对比测试。
_force_sqlite = os.environ.get('DB_ENGINE', '').strip().lower() == 'sqlite'

if os.environ.get('DB_NAME') and not _force_sqlite:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': os.environ['DB_NAME'],
            'USER': os.environ.get('DB_USER', 'root'),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', '127.0.0.1'),
            'PORT': os.environ.get('DB_PORT', '3306'),
            'OPTIONS': {'charset': 'utf8mb4'},
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


# ---------- 密码校验规则 ----------
# 注册表单（UserCreationForm / RegisterForm）在 set_password 时会用到这些规则
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# ---------- 国际化 ----------
LANGUAGE_CODE = 'zh-hans'      # 后台文案用简体中文
TIME_ZONE = 'Asia/Shanghai'    # 时区
USE_I18N = True
# USE_TZ=True：数据库里统一存 UTC 时间，Django 的 timezone.now() 返回带时区的对象
USE_TZ = True


# ---------- 静态文件 ----------
STATIC_URL = 'static/'


# ---------- 邮件 ----------
# 开发时邮件内容直接打印到控制台
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
