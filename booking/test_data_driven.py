# -*- coding: utf-8 -*-
"""
数据驱动测试（Data-Driven Testing）。

用例数据写在 test_data/order_cases.yaml 里；
这份测试代码只有一份，pytest 会把每一条数据展开成一条用例（用 id 命名）。
好处：加边界值/场景只需要改 YAML，不用复制粘贴测试函数。
"""
from pathlib import Path

import pytest
import yaml

CASES_FILE = Path(__file__).parent / "test_data" / "order_cases.yaml"
CASES = yaml.safe_load(CASES_FILE.read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_create_order_from_data(api_client, user, flight, make_flight, case):
    # 需要两条航班：CZ100 有 10 座（flight 夹具），MU200 只有 1 座（下面创建）
    make_flight("MU200", seats=1)
    api_client.login(user)                     # 下单接口要求登录

    # 只写业务动作，URL 和 JSON 细节都封装在 api_client 里
    resp = api_client.create_order(case["flight_code"], case["seats"])

    assert resp.status_code == case["expected_status"]
    if case.get("expected_error"):
        assert resp.json()["error"] == case["expected_error"]
    else:
        assert resp.json()["status"] == "held"
