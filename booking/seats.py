# -*- coding: utf-8 -*-
"""
座位号工具（纯函数，不依赖数据库）。

座位号规则：每排 6 个座位，A~F 列；第 1 排是 1A~1F，第 2 排是 2A~2F，以此类推。
    index=0  -> 1A
    index=5  -> 1F
    index=6  -> 2A

业务上「总座位数」不是单独存的一列，而是由不变量推导出来的：
    总座位数 = 剩余座位 seats + 所有未取消订单的座位数
这样只保留一个库存字段，不会出现「总座位数 / 剩余座位 / 已售座位」三份数据互相对不上。
"""
SEATS_PER_ROW = 6
ROW_LETTERS = "ABCDEF"


def seat_label(index):
    """第 index 个座位（从 0 开始）对应的座位号，例如 0 -> 1A。"""
    if index < 0:
        raise ValueError("seat index must be >= 0")
    row, col = divmod(index, SEATS_PER_ROW)
    return f"{row + 1}{ROW_LETTERS[col]}"


def seat_labels(capacity):
    """生成 capacity 个座位的座位号列表（按排、按列有序）。"""
    return [seat_label(i) for i in range(capacity)]
