# Locust 压测结果：SQLite vs MySQL

## 实验设置

- 机器：本机 Windows，Django 开发服务器（`runserver`，单进程），MySQL 8.0.39 / SQLite。
- 账号：`demo / demo12345`，先 `seed_demo_data.py` 重置数据（`PERF1` 航班 10000 座）。
- 脚本：`perf/locustfile.py`，20 个并发用户、每秒启动 5 个、持续 20 秒、无界面、只打印汇总。
- 混合任务权重：查询航班 4、ping 1、写流程（下单 → 支付 → 退票）2。
- 登录只在 `on_start` 走一次（网页表单登录拿 Session + CSRF），后续复用会话；否则每个请求都要做
  PBKDF2 密码校验（单次约 1.3~1.6 秒），测出来的是密码哈希耗时，不是业务接口耗时。

命令（先启动 `manage.py runserver`）：

```text
..\venv\Scripts\python.exe -m locust -f perf/locustfile.py --headless -u 20 -r 5 -t 20s ^
  --host http://127.0.0.1:8000 --only-summary --csv=perf/results/<sqlite|mysql>
```

## 结果对比

| 指标 | SQLite | MySQL 8.0 |
|---|---|---|
| 总请求数 | 302 | 268 |
| 失败数 | 8（2.65%） | 0 |
| 吞吐（req/s） | 16.14 | 15.47 |
| 聚合平均响应时间 | 103.7 ms | 113.1 ms |
| 查询航班平均 | 11.8 ms | 9.0 ms |
| 下单平均 | 25.6 ms（含失败） | 15.6 ms |
| 支付平均 | 20.2 ms（含失败） | 11.2 ms |
| 退票平均 | 20.1 ms（含失败） | 11.2 ms |
| 登录 POST 平均 | 1315.9 ms | 1364.4 ms |

原始数据：[SQLite stats](results/sqlite_stats.csv)、[SQLite failures](results/sqlite_failures.csv)、
[MySQL stats](results/mysql_stats.csv)、[MySQL failures](results/mysql_failures.csv)。

## 失败原因：SQLite 的整库写锁

SQLite 的失败集中在**写接口**：下单 4 次、支付 2 次、退票 2 次，全部是 HTTP 500。服务端日志的关键行：

```text
Internal Server Error: /api/orders/
sqlite3.OperationalError: database is locked
```

原因：

1. SQLite 是单文件数据库，同一时刻只允许一个写事务；并发写入时后来的事务拿不到写锁，超过
   busy timeout 就抛 `database is locked`。
2. Django 在 SQLite 上会忽略 `select_for_update()`（没有行锁语义），服务层“先锁航班行再扣库存”
   在 SQLite 上退化成了“整库写锁 + 冲突报错”，而不是排队执行。
3. MySQL InnoDB 有行级锁：并发下单会对同一个 `Flight` 行加 `SELECT ... FOR UPDATE`，后到的事务
   等待前一个提交后继续，因此 0 失败，且能保证不超卖（见 `booking/test_concurrency.py`）。

## 切到 MySQL 后

- 写接口的 500 消失（0 failures）。
- 业务接口（查询/下单/支付/退票）平均约 9~16 ms，P90 约 12~23 ms；写流程没有失败。
- 聚合平均被登录 POST（约 1.36 秒/次，PBKDF2 哈希）拉高，这是登录接口本身的成本，不是业务接口。
- 本机吞吐只有十几 req/s，瓶颈不是数据库，而是开发服务器和 `on_start` 登录；要测真实容量需要
  gunicorn/uWSGI + 多 worker，并单独压登录接口。

> 说明：这是本机开发服务器上的对比实验，用来定位“并发写锁”和验证 MySQL 行锁，不是生产容量基准。
