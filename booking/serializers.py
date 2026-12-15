# -*- coding: utf-8 -*-
"""DRF 序列化器：把模型对象转成 JSON 结构（本例只做输出，输入校验仍在视图里手动做）。"""
from rest_framework import serializers

from .models import Flight, Order


class FlightSerializer(serializers.ModelSerializer):
    # 覆盖成 FloatField，让价格输出数字（默认 DecimalField 会输出字符串）
    price = serializers.FloatField(read_only=True)

    class Meta:
        model = Flight
        fields = ["id", "code", "origin", "destination", "departure", "price", "seats"]


class OrderSerializer(serializers.ModelSerializer):
    # 订单里只存了 flight 外键，这里额外输出航班号，前端/测试用起来方便
    flight_code = serializers.CharField(source="flight.code", read_only=True)
    amount = serializers.FloatField(read_only=True)

    class Meta:
        model = Order
        fields = ["id", "flight_code", "seats", "status", "amount", "created_at"]
