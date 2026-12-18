# -*- coding: utf-8 -*-
"""
DRF 序列化器（Serializer）：模型对象 <-> 可输出为 JSON 的数据。

这个项目只用它做「输出」：把 Flight / Order 对象转成字典，交给 Response。
输入校验（比如 seats 必须是正整数）是在 views.py 里手动写的，方便给出定制的中文错误信息。
"""
from rest_framework import serializers

from .models import Flight, Order


class FlightSerializer(serializers.ModelSerializer):
    # ModelSerializer 会自动按 model 字段生成 serializer 字段，但这里单独声明 price，
    # 是为了输出数字而不是字符串（默认 DecimalField 会序列化成 "1200.00" 这种字符串）。
    price = serializers.FloatField(read_only=True)

    class Meta:
        model = Flight            # 对应哪个模型
        fields = ["id", "code", "origin", "destination", "departure", "price", "seats"]
        # 只列出要输出的字段；不写的字段不会出现在 JSON 里


class OrderSerializer(serializers.ModelSerializer):
    # 订单模型里存的是 flight 外键；用 source="flight.code" 直接从关联的航班对象里取航班号，
    # 这样接口返回 {"flight_code": "CZ100"}，前端/测试不用再存一个 flight_id 去查。
    flight_code = serializers.CharField(source="flight.code", read_only=True)
    # 同 FlightSerializer.price：金额输出成数字
    amount = serializers.FloatField(read_only=True)

    class Meta:
        model = Order
        # created_at 是 DateTimeField，DRF 会输出 ISO 时间字符串
        # seat_numbers 是 JSONField，输出成字符串数组，例如 ["1A", "1B"]
        fields = ["id", "flight_code", "seats", "seat_numbers", "status", "amount", "created_at"]
