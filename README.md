# django-lab：Django 项目测试练习

练习用项目（不是简历里的真实平台）。业务规则和 `../test-lab` 一致：航班占座、支付、24 小时内不可退票。

## 目录

| 文件 | 作用 |
|---|---|
| `booking/models.py` | `Flight`、`Order` 两个模型（对应数据库两张表） |
| `booking/services.py` | 业务逻辑：`hold_seats` / `pay_order` / `cancel_order`，出错抛 `BookingError` |
| `booking/views.py` | HTTP 视图，解析请求、调 services、返回 JSON |
| `booking/urls.py` | 路由，挂在 `/api/` 下 |
| `booking/conftest.py` | 测试夹具：`make_flight`、`flight`、`post_json` |
| `booking/test_smoke.py` | 冒烟测试 |
| `booking/test_models.py` | 模型测试：默认值、唯一约束、外键 |
| `booking/test_services.py` | 业务逻辑测试（不经过 HTTP） |
| `booking/test_api.py` | 接口测试：用 Django 的 `client` 夹具发请求 |
| `booking/test_ui.py` | UI 自动化：用 Playwright 驱动真实浏览器走“查询 → 下单” |
| `booking/templates/booking/flights.html` | 练习页面 `/ui/`（查询表单、下单按钮、JS fetch） |
| `booking/ui_urls.py` | `/ui/` 的路由 |
| `pytest.ini` | `DJANGO_SETTINGS_MODULE = flight_site.settings` |

## 常用命令（都在 django-lab 目录下执行）

```text
..\venv\Scripts\python.exe manage.py check
..\venv\Scripts\python.exe manage.py makemigrations booking
..\venv\Scripts\python.exe manage.py migrate
..\venv\Scripts\python.exe manage.py runserver
..\venv\Scripts\python.exe -m pytest -v
```

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/ping/` | 健康检查 |
| GET | `/api/flights/?origin=广州&destination=北京` | 查有余票的航班 |
| GET | `/api/flights/CZ100/` | 航班详情 |
| POST | `/api/orders/` | `{"flight_code": "CZ100", "seats": 2}` 下单 |
| POST | `/api/orders/1/pay/` | 支付 |
| POST | `/api/orders/1/cancel/` | 退票 |

## pytest-django 关键点

- **`db` 夹具**：用例要访问数据库就必须声明它（或给用例加 `@pytest.mark.django_db`），否则报
  `RuntimeError: Database access not allowed`。每个用例跑完会自动回滚，互不影响。
- **`client` 夹具**：Django 测试客户端，在进程内模拟请求，不需要真的启动服务器。
  表单默认发表单格式，发 JSON 要写 `client.post(url, data=json.dumps(payload), content_type="application/json")`。
- **测试数据库**：pytest 会自动建一个独立的测试库（SQLite 下是内存库），不会动你的 `db.sqlite3`。
- **`refresh_from_db()`**：校验副作用时用它从数据库重新读，而不是相信内存里的对象。

## UI 自动化（Playwright）

- 打开 `/ui/` 是一个带 JS 的机票查询/下单页面（`booking/templates/booking/flights.html`）。
- 测试用 `pytest-playwright` 的 `page` 夹具（真实浏览器标签页）+ pytest-django 的 `live_server` 夹具（临时起一个真的 Django 服务）。
- 浏览器只装了无头内核，放在 `..\ms-playwright`；`booking/conftest.py` 已设置 `PLAYWRIGHT_BROWSERS_PATH`，直接跑测试即可。
- 两条用例：`test_search_and_book_flight_in_browser`（检索 → 点击下单 → 断言提示与库存）、`test_empty_search_shows_hint`（空结果提示）。
- UI 测试用了 `@pytest.mark.django_db(transaction=True)`：数据要真正提交，`live_server` 线程里的视图才查得到。
- `booking/conftest.py` 里还设了 `DJANGO_ALLOW_ASYNC_UNSAFE=true`：pytest-playwright 的同步 API 会在主线程维持事件循环，Django 检测到“异步上下文里调同步 ORM”会拒绝，这个开关放行。
- 目前只装了 headless shell，`--headed` 看界面需要另装完整 Chromium：`..\venv\Scripts\python.exe -m playwright install chromium`。

```text
..\venv\Scripts\python.exe -m pytest booking/test_ui.py -q   # 2 passed
..\venv\Scripts\python.exe -m pytest -q                      # 26 passed
```

## 性能测试（Locust）

前置：`..\venv\Scripts\python.exe seed_demo_data.py`（会建一条 `PERF1` 航班，10000 座，专供压测下单用），并保持 `manage.py runserver` 在跑。

```text
:: 无界面：20 个并发用户、每秒启动 5 个、持续 20 秒，只打印汇总
..\venv\Scripts\python.exe -m locust -f perf/locustfile.py --headless -u 20 -r 5 -t 20s --host http://127.0.0.1:8000 --only-summary

:: 图形界面：浏览器打开 http://localhost:8089，在页面上填用户数/启动速率
..\venv\Scripts\python.exe -m locust -f perf/locustfile.py --host http://127.0.0.1:8000
```

`perf/locustfile.py` 里的 `BookingUser` 有三类任务（权重 4/1/2）：

- 查询航班（只读）：`GET /api/flights/`
- ping（基线）：`GET /api/ping/`
- 下单 → 支付 → 退票（写流程）：`PERF1` 下单 1 座、支付、退票，把座位还回去

一次实测（20 用户 / 20 秒）的大致结果：278 个请求、约 15 req/s、聚合平均 15ms、P95 30ms、P99 85ms；但有 7 个失败（2.5%），全部是并发写时的 500。看服务端日志是 `sqlite3.OperationalError: database is locked`——SQLite 同一时刻只允许一个写事务，20 个用户同时下单/支付就会撞锁。这不是 Locust 的问题，正是性能测试要暴露的瓶颈：真实项目要换 MySQL/PostgreSQL，或降低写并发、加锁等待/重试。只读的查询请求 0 失败。

## CI（GitHub Actions）

- `requirements.txt`：跑测试需要的依赖（Django、DRF、pytest、pytest-django、playwright、pytest-playwright）。
- `.github/workflows/ci.yml`：push / PR 时在 Ubuntu 上自动：装 Python 3.12 → `pip install -r requirements.txt` → `python -m playwright install --with-deps chromium` → `python -m pytest -q`。
- `.gitignore`：忽略 `db.sqlite3`、`ms-playwright/`、`__pycache__/`、`.pytest_cache/`、`.venv/`。
- 本地模拟过一次 CI：新建空虚拟环境 → 只装 `requirements.txt` → `pytest -q` → **26 passed**，说明依赖清单是完整的。
- 要真正跑起来：在 GitHub 建一个空仓库（不要勾选自动生成 README），把本目录 push 上去，Actions 页会自动出现一次 `CI` 运行。认证用 GitHub Desktop 或 Git Credential Manager 登录最省事。

```text
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git branch -M main
git push -u origin main
```
