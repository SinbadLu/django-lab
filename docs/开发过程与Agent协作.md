# 开发过程与 Agent 协作

面试时如果被问“任务怎么拆的、上下文怎么给、Agent 生成完你怎么验收”，可以按下面的过程回答。
原则：**需求拆解、架构决策、关键链路复核、联调与验收由我负责；Agent 承担脚手架、重复性实现、
用例补全和文档初稿；所有“完成”以测试、CI 和人工复核为准。**

## 1. 任务拆分与上下文供给

按“数据模型 → 路由/接口契约 → 业务规则 → 测试验收”拆成可以独立验收的小任务，每块都给出：

- 相关文件（先读再改）和当前数据结构；
- 接口契约（方法、路径、请求/响应、状态码、错误信息）；
- 业务规则和不变量（库存、座位、状态机、权限、并发）；
- 已有夹具/测试和必须覆盖的验收场景；
- 不在本次范围的内容（防止一次改太多）。

| 模块 | 提供给 Agent 的上下文 | 验收标准（主要证据） |
|---|---|---|
| 认证 | `accounts` 现有代码、`AUTH_USER_MODEL`、Django `LoginView`/DRF 认证方式 | 注册/登录/退出；手机号必填/唯一；用户名或手机号登录；未登录 401（`test_accounts.py` 8 条） |
| 航班/订单模型 | 字段、外键策略、状态枚举、Decimal、索引 | 唯一约束、PROTECT/CASCADE、排序与索引（`test_models.py` 5 条） |
| 下单/支付/退票 | 状态机、24h 规则、权限、事务边界 | 单元测试 21 条，含超卖、边界、越权、无副作用 |
| REST API | URL、DRF 权限、错误码映射、JSON 字段 | `test_api.py` 16 条；未登录 401、别人订单 404 |
| 在线选座 | 座位号规则、JSONField、容量不变量、旧数据迁移要求 | 座位图/选座/冲突/释放/回填；UI 选座（服务/API/UI 用例） |
| 并发与 MySQL | 行锁语义、测试夹具、线程与连接管理 | MySQL 2 条并发用例；Locust 对比结果（`perf/RESULTS.md`） |
| 测试工程 | API Client、Page Object、YAML 数据驱动、Allure | 67 条用例分层分布；`docs/测试用例清单.md` |
| CI | 依赖、数据库服务、迁移检查、Allure 上传 | `.github/workflows/ci.yml` 双库矩阵；Actions 结果 |

## 2. 质量闭环：生成 → 自查 → 验证 → 修正

1. **生成**：按任务卡生成/修改代码，只动约定范围内的文件。
2. **自查**：Agent 对照 `AGENTS.md` 检查是否绕过 services、锁范围、迁移、错误处理、测试副作用。
3. **验证**：本地跑 MySQL/SQLite 全量测试、Django check、`makemigrations --check`；关键路径再跑 UI/HTTP/并发。
4. **人工复核**：我重点复核登录鉴权、选座下单、支付/退票、迁移和 CI；发现口径/规则不一致就打回修正，
   补上验收测试后再合并。
5. **回归**：push/PR 触发 GitHub Actions，SQLite 和 MySQL 两个任务都通过才算完成。

## 3. 过程里被复核/测试抓到的真实问题

这些是实际调试过程中出现并修正的问题，适合用 STAR 法则讲：

- **SQLite 并发写锁**：Locust 20 用户压测时写接口出现 HTTP 500，服务端日志 `database is locked`；
  定位到 SQLite 整库写锁和 `select_for_update` 失效，迁移 MySQL 后 0 失败，并补 `test_concurrency.py`
  两条并发用例固定“不超卖/同一座位只一单”。
- **手机号迁移顺序**：把空手机号清洗成 NULL 必须发生在“改为可空”之后、“加唯一约束”之前；
  顺序反了会报 `Column 'phone' cannot be null`。最终迁移拆成“可空 → 清洗 → 唯一”三步。
- **选座冲突**：座位号不仅要校验合法/重复，还要在锁内读取未取消订单判断占用；退票后释放，靠
  `test_hold_rejects_invalid_seat_selection`、`test_concurrent_same_seat_only_one_wins` 固定。
- **支付锁粒度过大**：支付不改库存，最初 `select_for_update().select_related("flight")` 会顺便锁航班行，
  阻塞同航班下单；改为只锁订单行后更合理，并用测试/HTTP 流程回归。
- **压测口径**：登录 POST 单次约 1.36 秒（PBKDF2），如果把 Basic Auth 放到每个请求，测的是密码哈希；
  改为 `on_start` 登录一次、后续复用 Session + CSRF。
- **真实 HTTP 的 CSRF**：Django test client 往往看不出真实 Cookie/CSRF 问题，补 `test_http.py`
  用 requests + live_server 走登录表单 → Session → `X-CSRFToken` → 选座下单 → 支付 → 退票。
- **SQLite UI 首屏并发**：CI 的 SQLite 任务里，页面首屏同时发 `/api/flights/` 和 `/api/orders/` 两个请求，
  在共享内存测试库 + live_server 多线程下偶发 `InterfaceError: bad parameter or other API misuse`，
  导致 `get_by_test_id("results")` 为空；把首屏初始化改成串行 `await search(); await loadOrders();`
  后回归通过。这个问题说明真实浏览器/真实 HTTP 测试能抓到 Django test client 看不到的并发问题。

## 4. 我负责 vs Agent 负责（面试口径）

- **我负责**：需求拆解、数据库/接口/状态机设计、关键链路的 review 与补测、联调、迁移方案、性能实验分析、
  测试策略与 CI 门禁、最终验收。
- **Agent 负责**：按模块生成脚手架与重复实现、补全样板测试/数据/文档初稿、按规范自查。
- **怎么证明我理解了**：能现场解释 `hold_seats` 每一步、锁范围、状态机、迁移顺序、CSRF、测试分层；
  能改一个规则并跑对应测试；能说出已知限制和改进方案。不是“Agent 生成完就直接交”。

## 5. 项目演进顺序（对应提交历史）

1. Django 工程 + Flight/Order 模型 + 占座/支付/退票服务 + pytest/接口/UI 测试 + CI。
2. 自定义用户模型 + 手机号认证 + 订单归属 + DRF 权限。
3. MySQL 8.0 / Django 5.2 LTS 环境配置与验证。
4. API Client、数据驱动、Page Object、Allure 报告。
5. 在线选座（座位号、座位图、冲突校验、迁移回填）、手机号唯一/登录、并发测试、MySQL 双库 CI。
6. Apifox/Postman 断言集合、面试准备文档与压测证据。

更细的问答见 [`面试准备.md`](面试准备.md)，规范见仓库根目录 [`AGENTS.md`](../AGENTS.md)。
