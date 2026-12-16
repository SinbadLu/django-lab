# django-lab：Django 项目测试练习

练习用项目（不是简历里的真实平台）。业务规则和 `../test-lab` 一致：航班占座、支付、24 小时内不可退票。
当前版本补齐了简历里写的功能：自定义用户模型 + 登录注册、选座购票、我的订单管理；接口用 Django REST Framework 实现并加了登录校验。

## 目录

| 文件 | 作用 |
|---|---|
| `accounts/models.py` | 自定义用户 `User(AbstractUser)`，加了 `phone` 字段；`AUTH_USER_MODEL = accounts.User` |
| `accounts/views.py`、`forms.py`、`urls.py` | 注册、登录、退出（Django 自带 `LoginView`/`LogoutView` + 注册表单） |
| `accounts/templates/accounts/` | 登录页、注册页 |
| `booking/models.py` | `Flight`、`Order` 两个模型；`Order.user` 外键记得住订单属于谁 |
| `booking/services.py` | 业务逻辑：`hold_seats` / `pay_order` / `cancel_order`，都要带 `user`，只能操作自己的订单 |
| `booking/serializers.py` | DRF 序列化器：航班/订单对象 → JSON |
| `booking/views.py` | DRF 接口视图（`@api_view`）+ 需要登录的 UI 页面；订单接口用 `IsAuthenticated` |
| `booking/urls.py` | 接口路由，挂在 `/api/` 下 |
| `booking/conftest.py` | 测试夹具：`make_flight`、`flight`、`user`、`post_json`、`api_client`；按文件名给 Allure 自动打 feature 标签 |
| `booking/api_client.py` | 接口客户端封装 `BookingApiClient`：URL、JSON 序列化、登录 |
| `booking/pages.py` | UI Page Object：`LoginPage`、`FlightsPage` 封装元素定位和操作 |
| `booking/test_smoke.py` | 冒烟测试 |
| `booking/test_models.py` | 模型测试：默认值、唯一约束、外键、订单归属 |
| `booking/test_services.py` | 业务逻辑测试（不经过 HTTP），含越权支付/退票 |
| `booking/test_api.py` | 接口测试：登录校验、下单/支付/退票、只能看自己的订单（使用 `api_client`） |
| `booking/test_data/order_cases.yaml` | 数据驱动用例数据：下单的边界/超卖/非法航班 |
| `booking/test_data_driven.py` | 读取 YAML 并用 `parametrize` 展开成 7 条用例 |
| `booking/test_ui.py` | UI 自动化：Playwright + Page Object 走“登录 → 查航班 → 选座下单 → 支付 → 退票” |
| `booking/templates/booking/flights.html` | 页面 `/ui/`：查询、选座下单、我的订单（支付/退票按钮）、退出 |
| `booking/ui_urls.py` | `/ui/` 的路由 |
| `pytest.ini` | `DJANGO_SETTINGS_MODULE = flight_site.settings`；`--alluredir=allure-results` 输出 Allure 结果 |
| `seed_demo_data.py` | 重置演示数据 + 创建演示账号 `demo / demo12345` |
| `perf/locustfile.py` | Locust 压测脚本（`on_start` 走网页登录拿 session，后续带 CSRF 头） |
| `requirements.txt` | 测试依赖（含 `mysqlclient`） |

## 常用命令（都在 django-lab 目录下执行）

```text
..\venv\Scripts\python.exe manage.py check
..\venv\Scripts\python.exe manage.py makemigrations booking
..\venv\Scripts\python.exe manage.py migrate
..\venv\Scripts\python.exe manage.py runserver
..\venv\Scripts\python.exe -m pytest -v
```

## 数据库：SQLite 或 MySQL

默认没有 `.env` 时用 SQLite，测试和 CI 都不需要 MySQL。要用 MySQL：

> 本机实际配置：**Django 5.2.20（LTS）+ MySQL 8.0.39**，库名 `flight_lab`，账号 `luxinbo`，密码写在本地 `.env`（已 gitignore）。
> 为什么不用 Django 6.1：它要求 MySQL 8.4+，本机 MySQL 是 8.0.39，所以把 Django 定在仍支持 MySQL 8.0 的 5.2 LTS。

1. 建库（字符集用 utf8mb4）和用户：

   ```sql
   CREATE DATABASE flight_lab CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'your_mysql_user'@'localhost' IDENTIFIED BY 'your_password';
   GRANT ALL PRIVILEGES ON *.* TO 'your_mysql_user'@'localhost';
   FLUSH PRIVILEGES;
   ```

2. 把 `.env.example` 复制成 `.env`，填 `DB_NAME`、`DB_USER`、`DB_PASSWORD`、`DB_HOST`、`DB_PORT`（`.env` 已被 gitignore，不会提交）。
3. 需要安装驱动 `mysqlclient`（已写入 `requirements.txt`）。然后：

   ```text
   ..\venv\Scripts\python.exe manage.py migrate
   ..\venv\Scripts\python.exe seed_demo_data.py
   ..\venv\Scripts\python.exe -m pytest -q
   ```

4. `settings.py` 的逻辑：读到 `DB_NAME`（环境变量或 `.env`）就用 MySQL，否则用 SQLite。pytest 会自动建一个独立的测试库（`test_flight_lab`），用完销毁，不会动开发库；用户需要有建库/删库权限（所以示例里给了 `*.*` 权限，本机开发方便；生产要收窄）。CI 上没有 `.env`，所以跑的是 SQLite。
5. 本机已验证：MySQL 下 `pytest -q` 为 **43 passed**；无 `.env` 的 SQLite 模式同样 **43 passed**；`migrate` 和 `seed_demo_data.py` 也在 `flight_lab` 上执行成功。

## 接口

| 方法 | 路径 | 是否登录 | 说明 |
|---|---|---|---|
| GET | `/api/ping/` | 否 | 健康检查 |
| GET | `/api/flights/?origin=广州&destination=北京` | 否 | 查有余票的航班 |
| GET | `/api/flights/CZ100/` | 否 | 航班详情 |
| GET | `/api/orders/` | 是 | 当前用户自己的订单列表 |
| POST | `/api/orders/` | 是 | `{"flight_code": "CZ100", "seats": 2}` 下单 |
| POST | `/api/orders/1/pay/` | 是 | 支付自己的订单 |
| POST | `/api/orders/1/cancel/` | 是 | 退自己的订单 |

认证方式（DRF 全局配置）：
- 网页用 **Session** 登录（`/accounts/login/`）；
- Apifox / Locust 这类工具用 **Basic Auth**（`Authorization: Basic base64(demo:demo12345)`）；
- 订单接口都加了 `IsAuthenticated`，没登录返回 401；订单查询都带 `user=request.user`，别人的订单查不到（404）。

页面：
- `/accounts/register/` 注册，`/accounts/login/` 登录（登录后跳 `/ui/`），`/accounts/logout/` 退出（POST）。
- `/ui/` 需要登录，包含：查询、余票、座位数下拉、下单、我的订单（支付/退票）。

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
- 浏览器只装了无头内核，放在 `ms-playwright/`（django-lab 目录下，已 gitignore）；`booking/conftest.py` 检测到该目录时会设置 `PLAYWRIGHT_BROWSERS_PATH`，直接跑测试即可。
- 三条用例：`test_ui_requires_login`（未登录访问 `/ui/` 被重定向到登录页）、`test_search_book_pay_cancel_in_browser`（登录 → 选 2 座下单 → 支付 → 退票，断言页面文字和数据库库存）、`test_empty_search_shows_hint`（空结果提示）。
- UI 测试用了 `@pytest.mark.django_db(transaction=True)`：数据要真正提交，`live_server` 线程里的视图才查得到。
- `booking/conftest.py` 里还设了 `DJANGO_ALLOW_ASYNC_UNSAFE=true`：pytest-playwright 的同步 API 会在主线程维持事件循环，Django 检测到“异步上下文里调同步 ORM”会拒绝，这个开关放行。
- 目前只装了 headless shell，`--headed` 看界面需要另装完整 Chromium：`..\venv\Scripts\python.exe -m playwright install chromium`。

```text
..\venv\Scripts\python.exe -m pytest booking/test_ui.py -q   # 3 passed
..\venv\Scripts\python.exe -m pytest -q                      # 43 passed
```

## 测试框架增强

- **API Client 封装**：`booking/api_client.py` 的 `BookingApiClient` 把 URL、JSON 序列化、登录收在一起；`booking/conftest.py` 提供 `api_client` 夹具。用例只写 `api_client.create_order("CZ100", 2)`，接口地址/字段变了只改 client。`test_api.py` 已全部改用它。
- **数据驱动**：`booking/test_data/order_cases.yaml` 存下单用例数据，`test_data_driven.py` 用 `pytest.mark.parametrize` 读 YAML，7 条用例覆盖取整边界、超卖、0/负数座位、非法航班；加数据只改 YAML。
- **Page Object**：`booking/pages.py` 定义 `LoginPage`、`FlightsPage`，UI 用例只写“登录、下单、支付、退票”，元素定位统一在页面对象里；定位用 `data-testid`。
- **Allure 报告**：`allure-pytest` 已写入 `requirements.txt`；`pytest.ini` 的 `--alluredir=allure-results --clean-alluredir` 让每次 pytest 自动生成原始结果；`conftest.py` 里的 autouse 夹具按测试文件名自动打 feature 标签（冒烟/账号/模型/业务/接口/数据驱动/UI）。
  生成 HTML 报告：

  ```text
  allure generate allure-results --clean -o allure-report
  ```

  本机 Allure CLI 在 `E:\新建文件夹\tools\allure-2.46.2\bin\allure.bat`，已生成 `allure-report/`（`allure-results/` 和 `allure-report/` 都已 gitignore）。CI 里也会下载 Allure CLI、生成并上传结果和报告 artifact。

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

压测结果对比：

- **SQLite 上**（20 用户 / 20 秒，已加登录）：264 个请求、约 14 req/s，业务接口平均十几毫秒；有 2 个失败（0.76%），全部是并发写的 500。服务端日志是 `sqlite3.OperationalError: database is locked`——SQLite 同一时刻只允许一个写事务，20 个用户同时下单/支付就会撞锁。**这就是性能测试暴露的瓶颈**。
- **切到 MySQL 8.0.39 后**（同样 20 用户 / 20 秒）：308 个请求、约 17 req/s，**0 失败**；查询/下单/支付/退票平均 10~14ms，P95 约 20~30ms。写锁的 500 消失了。

注意：登录接口单独看约 1.5~4 秒（Django 的 PBKDF2 密码哈希本来就慢），所以压测脚本只在 `on_start` 走一次网页登录、后续复用 session；如果每个请求都用 Basic Auth 带密码，测出来的全是密码校验耗时。

## CI（GitHub Actions）

- `requirements.txt`：跑测试需要的依赖（Django 5.2.20、DRF、pytest、pytest-django、playwright、pytest-playwright、mysqlclient、allure-pytest、PyYAML）。
- `.github/workflows/ci.yml`：push / PR 时在 Ubuntu 上自动：装 Python 3.12 → 装 MySQL 客户端头文件（编译 mysqlclient 用）→ `pip install -r requirements.txt` → `python -m playwright install --with-deps chromium` → `python -m pytest -q` → 下载 Allure CLI → 生成 HTML 报告 → 上传 `allure-results` / `allure-report` artifact。CI 上没有 `.env`，所以测试走 SQLite。
- `.gitignore`：忽略 `db.sqlite3`、`.env`、`ms-playwright/`、`__pycache__/`、`.pytest_cache/`、`.venv/`。
- 本地模拟过一次 CI：新建空虚拟环境 → 只装 `requirements.txt` → `pytest -q`。这次是在加入认证之前做的（当时 26 passed，Django 还是 6.1）；之后新增的是 accounts 应用、API client、数据驱动、Page Object 和 Allure，本机 venv 在 Django 5.2.20 下全量 **43 passed**（MySQL 和 SQLite 都验证过）。
- 要真正跑起来：在 GitHub 建一个空仓库（不要勾选自动生成 README），把本目录 push 上去，Actions 页会自动出现一次 `CI` 运行。认证用 GitHub Desktop 或 Git Credential Manager 登录最省事。

```text
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git branch -M main
git push -u origin main
```
