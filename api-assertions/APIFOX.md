# Apifox 接口断言

接口断言集合放在本目录的 [`collection.json`](collection.json)（Postman Collection v2.1 格式），
环境变量在 [`environment.json`](environment.json)。Apifox 兼容 Postman 的 `pm.test`
脚本，可以直接导入运行，因此只维护一份集合，不复制两份。

## 导入步骤

1. 在 `django-lab` 目录执行 `..\venv\Scripts\python.exe seed_demo_data.py` 和
   `..\venv\Scripts\python.exe manage.py runserver`。
2. Apifox → 项目 → 导入 → 选择 Postman 格式 → 导入 `collection.json` 和 `environment.json`。
3. 选择环境 `django-lab local`（`baseUrl = http://127.0.0.1:8000/api`）。
4. 按 01 → 12 的顺序运行。集合级使用 Basic Auth（`demo / demo12345`），第 11 条请求单独设为
   No Auth，用来验证未登录返回 401；如果导入后未识别该请求级配置，请手动把该请求认证切换为 No Auth。

## 断言覆盖

- 公开查询：`ping`、航班列表/详情、座位图（结构、字段、至少两个可选座位）。
- 选座下单：`seat_numbers` 与选择一致；金额、状态、订单号；变量串起来驱动支付/退票。
- 状态机：支付成功、退票退款金额、重复退票 400。
- 异常/业务规则：航班不存在 404、超卖 400。
- 鉴权/数据归属：无认证 401、我的订单只返回当前用户并包含刚退掉的订单。

每个请求的断言脚本在 `collection.json` 的 `event[].script.exec` 里；逐条说明见
[`README.md`](README.md)。
