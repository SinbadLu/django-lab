# 畅游 · 在线机票预订平台

[![CI](https://github.com/SinbadLu/django-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/SinbadLu/django-lab/actions/workflows/ci.yml)

基于 **Django 5.2 (LTS) + Django REST Framework** 的 B/S 架构机票预订系统（毕业设计）。
覆盖用户认证、航班查询、在线选座、占座下单、支付、退票、订单管理与后台管理，并配套完整的测试工程。

- **在线选座**：座位图接口 + 页面座位图；后端校验座位号合法/重复/已被占用，退票自动释放座位。
- **认证**：自定义用户模型（手机号唯一）；用户名或手机号都能登录；网页 Session + DRF Basic Auth。
- **并发安全**：`select_for_update()` 行锁；MySQL 8.0 下并发下单不超卖、同一座位只成交一单。
- **测试工程**：**67 条**自动化用例（pytest / pytest-django / requests / Playwright / Allure），
  Apifox/Postman 接口断言，Locust 压测，GitHub Actions 在 SQLite 与 MySQL 上双库全量回归。

## 功能

| 模块 | 能力 | 位置 |
|---|---|---|
| 用户认证 | 注册（手机号必填且唯一）、登录（用户名或手机号）、退出 | `accounts/` |
| 航班查询 | 按出发地/目的地查有余票航班、航班详情、座位图（公开接口） | `booking/views.py`、`api/` |
| 在线选座购票 | 页面选座、提交座位号下单；不传座位号时自动分配最早可用座位 | `booking/templates/booking/flights.html`、`booking/services.py` |
| 订单管理 | 我的订单（仅本人）、支付、退票、退款金额 | `booking/views.py`、`booking/services.py` |
| 后台管理 | 航班/订单/自定义用户的后台列表与编辑 | `booking/admin.py`、`accounts/admin.py` |
| 测试工程 | 单元/接口/数据驱动/黑盒 HTTP/并发/UI；Allure 报告；CI | `booking/test_*.py`、`accounts/test_accounts.py`、`.github/workflows/ci.yml` |
| 接口断言 | Apifox/Postman 可直接导入的 12 个请求 + `pm.test` 断言 | `api-assertions/` |
| 性能测试 | Locust 混合场景；SQLite/MySQL 对比与锁冲突定位 | `perf/` |

技术栈：Python 3.12、Django 5.2.20、Django REST Framework 3.18、MySQL 8.0.39（INNODB）、
SQLite（CI/零配置回退）、pytest 9、pytest-django、requests、Playwright、pytest-playwright、
Allure、Locust、PyYAML、GitHub Actions。本机验证环境为 Windows + Django 5.2.20 + MySQL 8.0.39。

## 快速开始

以下命令都在 `django-lab` 目录执行，Python 使用上级目录的虚拟环境。

```text
..\venv\Scripts\python.exe manage.py migrate
..\venv\Scripts\python.exe seed_demo_data.py
..\venv\Scripts\python.exe manage.py runserver
```

浏览器打开 <http://127.0.0.1:8000/accounts/login/>。演示账号：

- 用户名 `demo`，密码 `demo12345`，手机号 `13800000000`（用户名或手机号都可以登录）
- `seed_demo_data.py` 会重建演示航班：CZ100（广州→北京，余票 10）、MU200（1 座）、
  CA300（广州→上海，已售罄）、PERF1（广州→深圳，10000 座，压测专用）。

跑测试：

```text
:: MySQL（本机 .env 已配置）下全量：67 passed
..\venv\Scripts\python.exe -m pytest -q

:: 强制用 SQLite（即使存在 .env）：65 passed, 2 skipped（2 条并发用例按设计跳过）
:: cmd:        set DB_ENGINE=sqlite && ..\venv\Scripts\python.exe -m pytest -q
:: PowerShell: $env:DB_ENGINE='sqlite'; ..\venv\Scripts\python.exe -m pytest -q
```
只跑某一层：

```text
..\venv\Scripts\python.exe -m pytest booking/test_services.py -q
..\venv\Scripts\python.exe -m pytest booking/test_api.py booking/test_http.py -q
..\venv\Scripts\python.exe -m pytest booking/test_ui.py -q
..\venv\Scripts\python.exe -m pytest booking/test_concurrency.py -q
```

Allure 报告（`pytest.ini` 已默认 `--alluredir=allure-results`）：

```text
E:\新建文件夹\tools\allure-2.46.2\bin\allure.bat generate allure-results --clean -o allure-report
```

本机 Playwright 浏览器在 `ms-playwright/`（已 gitignore）；`booking/conftest.py` 会自动设置
`PLAYWRIGHT_BROWSERS_PATH`。CI 上由 `python -m playwright install --with-deps chromium` 安装。

### 数据库：SQLite 或 MySQL

- 没有 `.env` 或没有 `DB_NAME` 时用 SQLite；`DB_ENGINE=sqlite` 可强制覆盖 MySQL `.env`。
- 本地用 MySQL：复制 `.env.example` 为 `.env`，填写 `DB_NAME/DB_USER/DB_PASSWORD/DB_HOST/DB_PORT`；
  `.env` 已被 gitignore。MySQL 库和账号示例：

```sql
CREATE DATABASE flight_lab CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'your_mysql_user'@'localhost' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON *.* TO 'your_mysql_user'@'localhost';
FLUSH PRIVILEGES;
```

- pytest 会自动建独立的测试库 `test_flight_lab`，用完销毁，不动开发库；执行测试的 MySQL 用户需要
  建库/删库权限（本机开发示例给了 `*.*`，生产要收窄）。
- CI 没有 `.env`：SQLite 任务自动走 SQLite；MySQL 任务通过环境变量注入 `DB_NAME` 等，连接
  `mysql:8.0` 服务并自动建 `test_flight_lab`。

## 业务规则

订单状态机：

```text
held（已占座/待支付） --pay--> paid（已支付） --cancel（起飞前 24h 外）--> cancelled
held --cancel（起飞前 24h 外）--> cancelled（未付款，退款 0）
```

- 下单扣 `Flight.seats`，退票加回；`select_for_update()` 锁航班行后再扣，防超卖。
- 座位号规则：每排 A~F 共 6 座，第 1 排 1A~1F，第 2 排 2A~2F……；`Order.seat_numbers` 用 JSON 数组保存。
- 下单时可以不传 `seat_numbers`（快速下单/压测，自动分配最早的可用座位），也可以传具体座位号。
  服务层校验：数量与 `seats` 一致、不重复、是合法座位号、未被其他未取消订单占用。
- **总座位数不是单独一列**，而是不变量：`总座位数 = 飞行剩余 seats + 所有未取消订单的座位数`；
  座位图和下单都按这个不变量推导，避免三份数据不一致。
- 起飞时间已过的航班不能下单/支付；支付只能是自己的 `held` 订单。
- 退票：只能是自己的订单、未取消、且起飞前 **≥ 24 小时**（正好提前 24 小时可退；24 小时内/已起飞拒绝）。
  已支付订单退款金额 = 订单金额；未支付订单退款 0。
- 金额用 `DecimalField`，出参转数字；不使用 float 计算价格。
- 别人的订单查不到，统一返回 404，不泄露订单是否存在。
- 错误规则（业务/参数）→ 400；未登录 → 401；不存在/无权访问 → 404；创建成功 → 201。

## 架构与目录

请求链路：`URL → view（参数/鉴权）→ services（规则、事务、行锁）→ models（ORM）→ SQLite/MySQL`。
视图保持薄，业务规则集中在 `booking/services.py`，接口输出用 DRF Serializer 统一字段。

| 路径 | 说明 |
|---|---|
| `accounts/models.py` | 自定义用户 `User(AbstractUser)`：`phone` 唯一、可空（允许多个无手机号账号） |
| `accounts/backends.py` | `PhoneOrUsernameBackend`：先按用户名、再按手机号认证，网页与 Basic Auth 共用 |
| `accounts/forms.py`、`views.py` | 注册表单（手机号必填/唯一校验）、登录表单、`LoginView`/`LogoutView` |
| `booking/models.py` | `Flight`、`Order`（状态枚举、金额 Decimal、`seat_numbers` JSONField） |
| `booking/seats.py` | 座位号纯函数（每排 6 座），迁移/服务/测试共用 |
| `booking/services.py` | `hold_seats` / `seat_map` / `pay_order` / `cancel_order`：事务、`select_for_update`、规则 |
| `booking/views.py`、`urls.py` | 公开查询、座位图、订单列表/下单/支付/退票；DRF `@api_view` |
| `booking/serializers.py` | 航班/订单输出字段（含 `seat_numbers`） |
| `booking/templates/booking/flights.html` | 查询、快速下单、在线选座座位图、我的订单（支付/退票） |
| `booking/migrations/` | `0002`：`seat_numbers` 字段 + 已有未取消订单座位号回填；`0003`：订单 `(user, -created_at, -id)` 与 `(flight, status)` 联合索引；`accounts/0002`：手机号唯一/可空 |
| `booking/test_*.py`、`accounts/test_accounts.py` | 67 条自动化用例（见下） |
| `booking/conftest.py`、`api_client.py`、`pages.py` | 工厂夹具、接口客户端封装、UI Page Object |
| `booking/test_data/order_cases.yaml` | 数据驱动用例数据 |
| `perf/locustfile.py`、`perf/RESULTS.md` | Locust 混合场景脚本与 SQLite/MySQL 实测结果 |
| `seed_demo_data.py` | 重置演示数据与演示账号 |
| `api-assertions/` | Apifox/Postman 接口断言集合（12 个请求）、环境与导入说明 |
| `AGENTS.md` | 开发/协作规范：分层、认证、迁移、测试门禁、任务卡模板、人工复核清单 |
| `docs/开发过程与Agent协作.md` | 任务拆解、上下文供给、质量闭环、过程里抓到的问题、人/Agent 分工 |
| `docs/面试准备.md` | 项目讲解、设计决策、常见追问与回答、演示脚本 |
| `docs/测试用例清单.md` | `pytest --collect-only` 生成的全部 67 条用例清单 |

## API

| 方法 | 路径 | 登录 | 说明 |
|---|---|---|---|
| GET | `/api/ping/` | 否 | 健康检查 |
| GET | `/api/flights/?origin=广州&destination=北京` | 否 | 查有余票航班（售罄隐藏） |
| GET | `/api/flights/CZ100/` | 否 | 航班详情 |
| GET | `/api/flights/CZ100/seats/` | 否 | 座位图：`capacity`/`remaining`/`available_seats`/`taken_seats` |
| GET | `/api/orders/` | 是 | 当前用户自己的订单列表 |
| POST | `/api/orders/` | 是 | 下单：`{"flight_code":"CZ100","seats":2}`，可选 `"seat_numbers":["1C","2D"]` |
| POST | `/api/orders/1/pay/` | 是 | 支付自己的 `held` 订单 |
| POST | `/api/orders/1/cancel/` | 是 | 退自己的订单，返回退款金额 |

认证方式（DRF 全局配置）：

- 网页：Session 登录（`/accounts/login/`），POST 带 `X-CSRFToken`（页面从 cookie 读取）；
- Apifox/Postman/Locust：Basic Auth（`demo:demo12345`，也可用手机号 `13800000000`）；
- 订单接口都加 `IsAuthenticated`；订单查询都带 `user=request.user`，别人的订单 404。

示例：

```json
POST /api/orders/
{"flight_code": "CZ100", "seats": 2, "seat_numbers": ["1C", "2D"]}

201
{
  "id": 1,
  "flight_code": "CZ100",
  "seats": 2,
  "seat_numbers": ["1C", "2D"],
  "status": "held",
  "amount": 2400.0,
  "created_at": "2026-12-18T09:00:00+08:00"
}
```

## 认证与用户模型

- `AUTH_USER_MODEL = accounts.User`：`User` 继承 `AbstractUser` 并新增 `phone`（`unique=True, null=True`）。
- `Order.user` 使用 `settings.AUTH_USER_MODEL` 外键，`related_name="orders"`；不能直接 `import User`
  写死用户模型，否则以后换用户模型会破坏外键。
- 手机号允许 `NULL`：唯一约束允许多个 NULL，所以历史/后台账号可以没有手机号；注册表单手机号必填且校验重复。
- `PhoneOrUsernameBackend` 继承 `ModelBackend`，先用户名后手机号；账号不存在时也执行一次哈希校验，
  降低通过响应时间探测账号的风险。DRF Basic Auth 与网页 `LoginView` 都复用同一个后端。
- 网页 Session 登录用于 `/ui/`；DRF 对 Session Auth 会校验 CSRF（`X-CSRFToken` + `csrftoken` cookie）。

## 数据库迁移

- `booking/0002_order_seat_numbers.py`：加 `seat_numbers` JSONField，然后用 `RunPython` 按订单 id 顺序给已有
  未取消订单回填座位号（从 1A 开始）；可回滚。
- `accounts/0002_alter_user_phone.py`：先把 `""` 手机号规范化为 `NULL`、再改为可空、最后加唯一约束
  （分两步 `AlterField`，避免多个空串在加唯一索引时冲突）。
- `booking/0003_order_order_user_recent_idx_and_more.py`：按真实查询路径加联合索引（我的订单按用户+时间倒序；
  座位占用按航班+状态），MySQL 8.0 与 SQLite 均支持。
- 迁移在 MySQL 8.0.39 和 SQLite 上都验证过（`migrate`、`makemigrations --check --dry-run` 通过）。
- 测试库由 pytest 自动创建/销毁；生产变更前应先备份并评估大表加索引/加字段的锁表风险。

## 测试工程（67 条）

| 文件 | 条数 | 覆盖 |
|---|---:|---|
| `booking/test_smoke.py` | 2 | Django 配置/应用注册、ping |
| `accounts/test_accounts.py` | 8 | 注册（手机号必填/重复）、登录（用户名/手机号/错误密码）、退出 POST-only |
| `booking/test_models.py` | 5 | 字段/默认值、航班号唯一、手机号唯一、订单外键、航班删除保护 |
| `booking/test_services.py` | 21 | 占座/超卖/自动选座/指定选座/座位校验/释放、支付/退票/权限、24h 边界、起飞校验 |
| `booking/test_api.py` | 16 | 登录校验（401）、查询、下单、座位图/冲突、支付/退票、越权、非法 JSON |
| `booking/test_data_driven.py` | 7 | YAML 驱动的取整边界、超卖、0/负数、非法航班 |
| `booking/test_http.py` | 2 | requests 真实 HTTP：匿名 401、手机号 Basic Auth、Session+CSRF 选座下单/支付/退票 |
| `booking/test_concurrency.py` | 2 | MySQL 并发：3 座 8 线程不超卖；5 线程抢同一座位只 1 单成功 |
| `booking/test_ui.py` | 4 | 1 条 Django client（未登录跳转）+ 3 条 Playwright：下单/支付/退票全流程、空结果提示、在线选座 |
| **合计** | **67** | MySQL：67 passed；SQLite：65 passed + 2 skipped（并发） |

测试设计要点：

- **分层**：模型/服务层直接调函数验证规则与数据库副作用；API 层用 Django test Client（`BookingApiClient`
  封装 URL/JSON/登录）；HTTP 层用 `requests + live_server` 验证真实 Cookie/CSRF/Basic Auth；UI 层用
  Playwright + Page Object；并发层用多线程 + Barrier 验证临界区。
- **规则覆盖**：状态机（held→paid→cancelled）、边界（正好 24h、23:59:59）、超卖、重复退票/支付、座位重复/
  非法/被占、越权、无副作用（失败后库存和订单数不变）、副作用校验（`refresh_from_db`）。
- **数据驱动**：`order_cases.yaml` 7 组数据，一份测试代码展开 7 条用例。
- **隔离与可复用**：pytest fixture 工厂 `make_flight`、`user`、`api_client`；每个用例事务回滚；
  UI/HTTP/并发用 `transaction=True` 让 live_server/线程看到提交的数据。
- **并发测试只在 MySQL 跑**：SQLite 的 `select_for_update()` 是空操作，事务/行锁语义无法验证；
  测试跳过会明确写出原因，MySQL 任务真正执行。

本地结果（2026-12-18）：`MySQL 67 passed`；`SQLite 65 passed, 2 skipped`。
CI 在 Ubuntu 上矩阵运行两套数据库（`.github/workflows/ci.yml`），并上传 `allure-results-*`、
`allure-report-*` 工件。

## 接口断言（Apifox / Postman）

- 集合：`api-assertions/collection.json`（12 个请求 + 每个请求的 `pm.test` 后置脚本），
  环境：`api-assertions/environment.json`。
- Apifox 兼容 Postman 的 `pm.test`/`pm.expect`，直接导入即可；步骤见
  [`api-assertions/APIFOX.md`](api-assertions/APIFOX.md) 和 [`api-assertions/README.md`](api-assertions/README.md)。
- 断言覆盖：公开查询、座位图、选座下单座位号一致、支付、退款金额、404、超卖、重复退票、未登录 401、
  我的订单归属与状态；第 11 条请求单独用 No Auth 验证 401。
- 注意：集合是有状态的（`orderId` 等变量串起来），中途失败后先 `seed_demo_data.py` 再整体重跑。

## 性能测试（Locust）

脚本 `perf/locustfile.py`：20 用户 / 5 sps / 20s，任务权重查询 4、ping 1、下单→支付→退票 2；登录只在
`on_start` 走一次（避免把 PBKDF2 耗时算到每个请求上）。

实测（本机开发服务器，详细表与命令见 [`perf/RESULTS.md`](perf/RESULTS.md)）：

- **SQLite**：302 请求，8 失败（2.65%），16.14 req/s；失败集中在写接口且服务端日志为
  `sqlite3.OperationalError: database is locked`——SQLite 同一时刻只允许一个写事务，Django 在 SQLite 上
  忽略 `select_for_update()`，所以并发写会撞锁。**这是压测定位到的瓶颈**。
- **MySQL 8.0**：同样 20 用户/20 秒，268 请求、**0 失败**，15.47 req/s；业务接口平均 9~16ms、
  P90 约 12~23ms。行锁让同一航班的下单/支付/退票排队执行；登录 POST 单次约 1.36s（PBKDF2 哈希成本）。

## 已知限制与演进方向

- 支付是状态流转（模拟支付），没有接入真实支付网关/退款流水/幂等键；真实系统应加支付流水表和
  `Idempotency-Key`，把“改状态”和“调用支付”放进补偿/对账流程。
- `held` 订单没有超时释放；生产应加 `expires_at` + 定时任务（Celery Beat / 管理命令）释放过期占座。
- 座位布局固定每排 6 座，没有舱位/价格分级；>300 座的航班前端不渲染座位图（提示走快速下单），
  大航班可做分页/分区座位图。
- SQLite 不适合并发写；CI SQLite 任务跳过 2 条并发用例，MySQL 任务执行。
- 订单列表未分页；`Order.user` 删除级联删除订单；无审计日志/通知/验证码/邮件。
- 当前 `DEBUG=True`、开发用 `SECRET_KEY`、Basic Auth 走 HTTP；上线必须改环境变量注入密钥、关闭 DEBUG、
  HTTPS、安全 Cookie、限流与日志监控。页面插入后端数据前已做 HTML 转义，进一步可加 CSP。
- Locust 结果来自本机 `runserver` 单进程，吞吐（十几 req/s）受开发服务器与登录耗时影响，比较的是
  SQLite/MySQL 的并发写表现，不是生产容量基准。

## 简历要点与实现对应

| 简历表述 | 项目证据 |
|---|---|
| Django B/S、航班查询/在线选座购票/订单管理/用户认证 | `booking/views.py`、`booking/services.py`、`flights.html`、`accounts/`；UI 用例 4 条 |
| 定制用户模型，融合业务与 Django 认证 | `accounts/models.py` + `accounts/backends.py` + `AUTH_USER_MODEL`；手机号唯一/手机号登录测试 |
| 67 条 unit/API/UI 用例 | 上表 9 个文件 67 条；MySQL 67 passed，SQLite 65+2 skipped |
| Apifox 接口断言 | `api-assertions/collection.json` 12 个请求 + `pm.test`；导入说明在 `api-assertions/` |
| Playwright 页面流程 | `booking/test_ui.py` + `pages.py`（登录→查航班→下单→支付→退票、在线选座） |
| Locust 定位并发写锁并迁移 MySQL | `perf/locustfile.py`、`perf/RESULTS.md`；`booking/test_concurrency.py` |
| GitHub Actions 全量回归 | `.github/workflows/ci.yml`：SQLite + MySQL 8.0 矩阵、Django check、Allure 工件 |

更详细的讲解与追问回答见 [`docs/面试准备.md`](docs/面试准备.md)。
