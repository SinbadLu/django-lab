# -*- coding: utf-8 -*-
"""
视图层：
  - 页面视图（ui_page）用 Django 模板返回 HTML；
  - 接口视图用 Django REST Framework（@api_view + Response），需要登录的接口加 IsAuthenticated。
"""
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ParseError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from . import services
from .models import Flight
from .serializers import FlightSerializer, OrderSerializer
from .services import BookingError


def ping(request):
    """GET /api/ping/ -> {"status": "ok"}（不需要登录的普通 Django 视图）"""
    return JsonResponse({"status": "ok"})


@login_required
@ensure_csrf_cookie
def ui_page(request):
    """GET /ui/：必须登录才能访问；返回带 JS 的机票预订页面。"""
    # ensure_csrf_cookie：确保浏览器拿到 csrftoken cookie，页面里的 fetch POST 要带它
    return render(request, "booking/flights.html")


@api_view(["GET"])
@permission_classes([AllowAny])
def flight_list(request):
    """GET /api/flights/?origin=广州&destination=北京 —— 查询有余票的航班（公开接口）"""
    origin = request.query_params.get("origin", "").strip()
    destination = request.query_params.get("destination", "").strip()
    if not origin or not destination:
        return Response({"error": "origin and destination are required"}, status=400)

    flights = Flight.objects.filter(origin=origin, destination=destination, seats__gt=0)
    return Response({"items": FlightSerializer(flights, many=True).data})


@api_view(["GET"])
@permission_classes([AllowAny])
def flight_detail(request, code):
    """GET /api/flights/<code>/ —— 单个航班详情（公开接口）"""
    try:
        flight = Flight.objects.get(code=code)
    except Flight.DoesNotExist:
        return Response({"error": "flight not found"}, status=404)
    return Response(FlightSerializer(flight).data)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def orders(request):
    """
    GET  /api/orders/  查当前登录用户自己的订单列表
    POST /api/orders/  下单（请求体 {"flight_code": "CZ100", "seats": 2}）
    """
    if request.method == "GET":
        order_qs = request.user.orders.select_related("flight")
        return Response({"items": OrderSerializer(order_qs, many=True).data})

    # POST：解析 JSON 请求体；不是合法 JSON 时 DRF 会抛 ParseError
    try:
        data = request.data
    except ParseError:
        return Response({"error": "invalid JSON body"}, status=400)
    if not isinstance(data, dict):
        return Response({"error": "invalid JSON body"}, status=400)

    code = data.get("flight_code")
    seats = data.get("seats")
    if not isinstance(code, str) or not isinstance(seats, int) or isinstance(seats, bool):
        return Response({"error": "flight_code (string) and seats (int) are required"}, status=400)

    try:
        order = services.hold_seats(code, seats, request.user)
    except BookingError as exc:
        status = 404 if str(exc) == "flight not found" else 400
        return Response({"error": str(exc)}, status=status)
    return Response(OrderSerializer(order).data, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def pay_order(request, order_id):
    """POST /api/orders/<id>/pay/ —— 支付自己的订单"""
    try:
        order = services.pay_order(order_id, request.user)
    except BookingError as exc:
        status = 404 if str(exc) == "order not found" else 400
        return Response({"error": str(exc)}, status=status)
    return Response(OrderSerializer(order).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cancel_order(request, order_id):
    """POST /api/orders/<id>/cancel/ —— 退自己的订单"""
    try:
        refund = services.cancel_order(order_id, request.user)
    except BookingError as exc:
        status = 404 if str(exc) == "order not found" else 400
        return Response({"error": str(exc)}, status=status)
    return Response({"order_id": order_id, "refund": float(refund)})
