# -*- coding: utf-8 -*-
"""
Django 的「模型（Model）」就是数据库表的 Python 描述：
    一个类      -> 一张表
    一个属性    -> 表的一列
    一条对象实例 -> 表的一行记录

重要：改完这个文件不会立即改数据库，要执行两条命令：
    ..\\venv\\Scripts\\python.exe manage.py makemigrations booking   # 生成迁移脚本
    ..\\venv\\Scripts\\python.exe manage.py migrate                  # 按脚本改数据库

（迁移脚本在 booking/migrations/ 下，是 Django 自动生成的，一般不用手写。）
"""
from django.conf import settings
from django.db import models


class Flight(models.Model):
    """航班表。"""

    # CharField = 字符串列，max_length 必填；unique=True 表示数据库层面不允许重复
    code = models.CharField("航班号", max_length=10, unique=True)
    origin = models.CharField("出发地", max_length=50)
    destination = models.CharField("目的地", max_length=50)

    # DateTimeField = 日期时间列，存的是时间戳，查询出来是 datetime 对象
    departure = models.DateTimeField("起飞时间")

    # 金额用 Decimal 而不是 float，避免 0.1+0.2 这类二进制浮点误差
    price = models.DecimalField("单价", max_digits=8, decimal_places=2)

    # PositiveIntegerField = 非负整数列（数据库层也会加约束，不能存负数）
    seats = models.PositiveIntegerField("剩余座位", default=0)

    class Meta:
        # ordering 决定 Flight.objects.all() 默认按什么排：按航班号升序
        ordering = ["code"]

    def __str__(self):
        # Django 后台、日志、调试时打印对象用这个字符串
        return f"{self.code} {self.origin}→{self.destination}"


class Order(models.Model):
    """订单表。"""

    class Status(models.TextChoices):
        # TextChoices：枚举。数据库里存的是左边的值（"held"），后台显示右边的中文
        HELD = "held", "已占座"
        PAID = "paid", "已支付"
        CANCELLED = "cancelled", "已取消"

    # 订单属于哪个用户；用户删除时其订单也删除。user.orders 可反查他的全部订单
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orders")

    # ForeignKey = 多对一外键：多条 Order 指向一条 Flight
    #   on_delete=PROTECT      => 只要有订单引用这个航班，就不允许删航班
    #   related_name="orders"  => 反过来查：flight.orders.all() 拿到该航班的所有订单
    flight = models.ForeignKey(Flight, on_delete=models.PROTECT, related_name="orders")
    seats = models.PositiveIntegerField("座位数")

    # choices 限制只能取 Status 里列出的值；default 是新建订单时的初始状态
    status = models.CharField("状态", max_length=10, choices=Status.choices, default=Status.HELD)

    amount = models.DecimalField("总价", max_digits=10, decimal_places=2)

    # 选座结果：保存具体座位号，例如 ["1A", "1B"]。
    # JSONField 在 SQLite / MySQL 8 上都可用，保存的是 JSON 数组。
    # 默认空列表是为了兼容旧数据；新订单一定会由服务层写入座位号。
    seat_numbers = models.JSONField("座位号", default=list, blank=True)

    # auto_now_add=True：创建记录时自动填入当前时间，之后不再变
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        # 默认排序：创建时间新的在前；时间相同再按 id 倒序（保证顺序稳定）
        ordering = ["-created_at", "-id"]
        # 针对真实查询路径的联合索引：
        #   - 我的订单：WHERE user_id = ? ORDER BY created_at DESC, id DESC
        #   - 座位占用/库存计算：WHERE flight_id = ? AND status != 'cancelled'
        indexes = [
            models.Index(fields=["user", "-created_at", "-id"], name="order_user_recent_idx"),
            models.Index(fields=["flight", "status"], name="order_flight_status_idx"),
        ]

    def __str__(self):
        # self.pk 是主键 id；未保存到数据库时是 None
        return f"Order#{self.pk} {self.flight.code} x{self.seats} ({self.status})"
