# Apifox / Postman 接口断言集合

配合本仓库（django-lab）的机票接口使用。两个 JSON 文件可以直接导入 **Apifox 或 Postman**：

- `collection.json`：12 个请求 + 每个请求的后置脚本断言（Postman Collection v2.1 格式）
- `environment.json`：环境变量 `baseUrl = http://127.0.0.1:8000/api`

> 接口的订单/支付/退票需要登录。`seed_demo_data.py` 会创建演示账号 `demo / demo12345`（手机号
> `13800000000`）；集合级已配置 Basic Auth，导入后可直接运行。网页使用 Session 登录
> `/accounts/login/`，同一个账号也可以用手机号登录。

## 准备

在 `django-lab` 目录下开两个终端（或依次执行）：

```text
:: 终端 1：准备演示数据（CZ100 10座 / MU200 1座 / CA300 售罄 / PERF1 10000座）
..\venv\Scripts\python.exe seed_demo_data.py

:: 终端 2：启动服务，保持窗口不关
..\venv\Scripts\python.exe manage.py runserver
```

## 导入（Apifox）

1. 打开 Apifox → 项目 → 导入 → 选择 **Postman** 格式。
2. 依次选择 `collection.json` 和 `environment.json` 导入。
3. 选择环境 `django-lab local`，确认 `baseUrl = http://127.0.0.1:8000/api`。
4. 打开「运行」/测试用例，按 01 → 12 的顺序运行；每个请求的「后置脚本」里就是 `pm.test` 断言。
5. 断言全部通过：状态码、响应字段、错误信息、金额、座位号、状态机（重复退票）都会被检查。

Apifox 兼容 Postman 的 `pm.test` / `pm.expect` 脚本，导入后无需改写即可执行；参考
[Apifox：怎么用脚本做断言](https://docs.apifox.com/5838537m0.md)。第 11 条用请求级 `No Auth` 覆盖集合级
Basic Auth；如果导入后该请求仍带着认证，手动在「认证」里切到 No Auth，应断言 401。

## 导入（Postman）

1. Import → 选择 `collection.json` 导入整个集合；再 Import `environment.json`。
2. 右上角选择环境 `django-lab local`。
3. 点 `01 ping 健康检查` → Send，应看到 200 和 `{"status": "ok"}`。
4. 看 **Tests / Scripts → Post-response** 标签：绿色 PASS 即断言通过。
5. 右键集合 → Run collection → Run，按顺序执行 01~12，查看通过数/失败数和耗时。
   （命令行也可以：`newman run collection.json -e environment.json`，需要自行安装 Newman。）

> 注意：05 会占用 04 取到的两个座位，07 退票后释放。如果中途失败、导致座位/订单状态不对，
> 重新执行 `seed_demo_data.py` 后整体重跑即可。

## 这 12 个请求在验证什么

| 编号 | 请求 | 验证点 |
|---|---|---|
| 01 | `GET /ping/` | 服务和环境变量连通；环境变量 `{{baseUrl}}` |
| 02 | `GET /flights/?origin=广州&destination=北京` | 查询参数；响应字段；把航班号存进 `flightCode` |
| 03 | `GET /flights/{{flightCode}}/` | 动态路径参数；单航班详情 |
| 04 | `GET /flights/{{flightCode}}/seats/` | 座位图结构；至少有 2 个可选座位；把座位存进 `seatOne` / `seatTwo` |
| 05 | `POST /orders/`（带 `seat_numbers`） | 选座下单：201、held、金额/座位数与请求一致；保存 `orderId` / `orderAmount` |
| 06 | `POST /orders/{{orderId}}/pay/` | 支付：200、状态变为 `paid` |
| 07 | `POST /orders/{{orderId}}/cancel/` | 退票：200、退款金额等于订单金额 |
| 08 | `GET /flights/XX999/` | 异常路径：404 + `flight not found` |
| 09 | `POST /orders/` MU200×2 | 业务规则：超卖 400 + `not enough seats` |
| 10 | 再次 `cancel` | 状态机：重复退票 400 + `order already cancelled` |
| 11 | `POST /orders/` 无认证 | 鉴权：请求级 No Auth，必须返回 401 |
| 12 | `GET /orders/` | 订单归属：只返回当前用户订单；刚退掉的订单状态为 `cancelled` |

## 要记住的几个概念

- **Environment / Collection Variables**：`{{baseUrl}}` 是环境变量；`flightCode`、`seatOne`、`orderId`
  是脚本写进集合变量的运行时变量。换环境只改环境变量，不用改请求。
- **后置脚本（Tests）**：在 Postman 的 Tests / Apifox 的「后置脚本」里写 JS，
  `pm.test("名字", 函数)` 定义一条断言；`pm.response.json()` 取响应体；`pm.expect(a).to.eql(b)` 断言。
- **Collection Runner**：按顺序批量运行，前一步写入的变量后一步能用，最后看汇总报告。
- **和 pytest 的关系**：`booking/test_api.py`、`booking/test_http.py` 里的断言，在这里就是
  `pm.test` + `pm.expect`，只是语法换成了 JS、工具换成了 GUI。
