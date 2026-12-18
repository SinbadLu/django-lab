# AGENTS.md：畅游机票平台开发与协作规范

本文件约定在这个仓库里做需求拆分、生成代码、补测试和验收时的工程规则。人和 Coding Agent 都按它执行；
关键链路的最终验收由人负责。

## 1. 分层与边界

- 请求链路固定为 `URL → view → services → models`。**业务规则只写在 `booking/services.py`**，
  视图只做鉴权、参数类型校验和错误映射；禁止在视图/模板里直接改 `Flight.seats` 或订单状态。
- 金额用 `DecimalField`/`Decimal` 计算；时间用 `timezone.now()`（`USE_TZ=True`）。
- 座位规则：`booking/seats.py` 是座位号纯函数；`Order.seat_numbers` 保存选座结果；
  总座位数由不变量 `flight.seats + 未取消订单座位数` 推导，不新增冗余字段。
- 所有库存/座位写操作必须在 `@transaction.atomic` 内先锁航班行（`select_for_update()`）。
  锁范围：下单锁航班行；支付只锁订单行；退票锁订单行 + 航班行。改动锁范围必须重新跑并发测试。

## 2. 认证与权限

- 用户模型使用 `settings.AUTH_USER_MODEL` / `get_user_model()`，禁止在业务里直接 import 写死的 User。
- `accounts/backends.py` 统一处理用户名/手机号登录；网页 Session + DRF Basic Auth 共用。
- 订单接口必须 `IsAuthenticated`；查询条件必须带 `user=request.user`；别人的订单统一返回 404。
- 网页 POST 必须带 CSRF（cookie + `X-CSRFToken`）；退出只接受 POST。

## 3. 数据库与迁移

- 模型改动先 `makemigrations` 再 `migrate`，迁移文件必须提交；CI 会跑
  `manage.py makemigrations --check --dry-run`。
- 加唯一约束前先清洗旧数据（例如手机号空串 → NULL），必要时拆成“可空 → 数据迁移 → 唯一”多步。
- 已有数据需要回填时用 `RunPython` 数据迁移，并提供可回滚/幂等处理。
- 迁移必须在 MySQL 8.0 与 SQLite 两边都能跑通；测试库由 pytest 自动创建，不连开发库。
- 不提交 `.env`、`db.sqlite3`、`ms-playwright/`、Allure 产物。

## 4. 测试与验收（硬性门禁）

- 新增/修改业务规则必须同时新增/修改测试；不许只改测试“让它过”。
- 每条关键规则至少覆盖：正常路径 + 异常/边界 + 副作用（库存、订单、状态、归属）。
- 必须保留的测试类型：服务层（规则/事务）、API 层（鉴权/状态码）、真实 HTTP（Session/CSRF/Basic Auth）、
  并发（MySQL 行锁）、UI（Playwright 选座/下单/支付/退票）。
- 修改后本地至少执行：
  - `..\venv\Scripts\python.exe -m pytest -q`（MySQL）
  - `$env:DB_ENGINE='sqlite'; ..\venv\Scripts\python.exe -m pytest -q`（SQLite）
  - `manage.py check`、`manage.py makemigrations --check --dry-run`
- 并发用例只能因为数据库不支持而 skip，且 skip 原因要写明；不能在 MySQL 上 skip。
- 当前主工程基线：**67 条**用例；MySQL 67 passed；SQLite 65 passed + 2 skipped。数字变了要同步
  README、面试文档、CI 注释。

## 5. UI 与接口

- 接口返回字段/错误信息改动要同步 `api-assertions/collection.json` 的断言和 README API 表。
- 页面元素使用 `data-testid`；UI 用例只操作 `booking/pages.py` 的 Page Object。
- 渲染后端数据到 innerHTML 前必须转义（`escapeHtml`）。
- 前端错误处理：座位冲突时展示错误并刷新座位图，不能静默失败。

## 6. 交付与文档

- 用户可见功能/规则变化：更新 `README.md` 的功能/规则/API/测试统计。
- 新增文件或流程：更新目录表；面试材料保持可复现（命令、数字、文件路径）。
- 性能实验要保留可复现命令与原始 CSV；结论写进 `perf/RESULTS.md`，不要只写“快了”。
- 提交信息用英文祈使句；一次提交只做一类事（功能/测试/CI/文档尽量分开）。

## 7. 任务卡模板（给 Agent 的上下文）

```text
任务：
上下文：
  - 相关文件（先读再改）：
  - 数据模型/字段：
  - 接口/路由契约：
  - 已有测试与夹具：
验收标准：
  1. 正常路径（写清楚状态码/字段/数据库变化）
  2. 异常路径（错误信息/状态码/无副作用）
  3. 边界/并发（如适用）
  4. 需要同步的文档/集合
不在本次范围：
  ...
完成后自查：
  - 是否只在 services 改规则？锁范围是否变化？
  - 迁移是否需要数据回填？MySQL/SQLite 都能跑？
  - 测试是否拿到真实副作用，而不是只断响应？
  - 文档/用例数量是否同步？
```

## 8. 人工复核清单（关键链路）

登录/鉴权、在线选座、下单、支付、退票、迁移和 CI 是必须由人复核的链路：

1. 读 diff，确认没有绕过 `services` 写库存/订单；
2. 看并发/权限/幂等/失败无副作用是否覆盖；
3. 跑 MySQL + SQLite 全量测试，确认 skip 只有并发 SQLite；
4. 检查迁移顺序与回滚风险；
5. 对照简历/文档口径（67 条、双库、Apifox 12 请求、Locust 结果）。

更多过程记录见 [`docs/开发过程与Agent协作.md`](docs/开发过程与Agent协作.md)，面试问答见
[`docs/面试准备.md`](docs/面试准备.md)。
