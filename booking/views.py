# -*- coding: utf-8 -*-
"""
视图（View）：一个函数接收 HTTP 请求（HttpRequest），返回 HTTP 响应（JsonResponse）。

流程：URL 路由 -> 视图解析参数 -> 调用 services 里的业务函数 -> 把结果转成 JSON。
"""
import json

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import services
from .models import Flight
from .services import BookingError


def _flight_json(flight):
    """把一个 Flight 对象转成可以放进 JSON 的字典。"""
    return {
        "id": flight.id,
        "code": flight.code,
        "origin": flight.origin,
        "destination": flight.destination,
        # datetime 不能直接 JSON 序列化，转成 ISO 字符串（如 2026-12-18T10:00:00+08:00）
        "departure": flight.departure.isoformat(),
        # Decimal 转 float 方便前端/测试直接比较；金额精度要求很高时也可转字符串
        "price": float(flight.price),
        "seats": flight.seats,
    }


def _order_json(order):
    """把一个 Order 对象转成字典；order.flight.code 会顺带查出关联航班。"""
    return {
        "id": order.id,
        "flight_code": order.flight.code,
        "seats": order.seats,
        "status": order.status,
        "amount": float(order.amount),
    }


def _parse_json(request):
    """
    读取请求体里的 JSON。
    空请求体当作 {}；不是合法 JSON 时返回 None，由调用方返回 400。
    request.body 是 bytes，要先 decode 成 str 再 json.loads。
    """
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None


def ping(request):
    """GET /api/ping/ -> {"status": "ok"}"""
    return JsonResponse({"status": "ok"})


def ui_page(request):
    """GET /ui/：返回一个带 JS 的机票预订练习页面（给 UI 自动化练手）。"""
    # render 会去 booking/templates/booking/flights.html 找模板并返回 HTML
    return render(request, "booking/flights.html")


@require_GET
def flight_list(request):
    """GET /api/flights/?origin=广州&destination=北京 查询有余票的航班。"""
    # request.GET 是查询参数字典（QueryDict）；.get("origin", "") 取不到时返回默认 ""
    origin = request.GET.get("origin", "").strip()
    destination = request.GET.get("destination", "").strip()
    if not origin or not destination:
        # JsonResponse 第二个参数 status 指定 HTTP 状态码，默认 200
        return JsonResponse({"error": "origin and destination are required"}, status=400)

    # 链式过滤条件：出发地、目的地匹配，且余票大于 0（seats__gt 是 Django 的查询语法）
    flights = Flight.objects.filter(origin=origin, destination=destination, seats__gt=0)
    return JsonResponse({"items": [_flight_json(f) for f in flights]})


@require_GET
def flight_detail(request, code):
    """GET /api/flights/<code>/ 查询单个航班。code 由 URL 路由传进来。"""
    try:
        flight = Flight.objects.get(code=code)
    except Flight.DoesNotExist:
        return JsonResponse({"error": "flight not found"}, status=404)
    return JsonResponse(_flight_json(flight))


# @csrf_exempt：关闭 CSRF 校验（JSON 接口的客户端不会带表单里的 csrf token）。
# 真实项目里接口一般会加登录鉴权，这里为了练习方便先不加。
@csrf_exempt
@require_POST
def create_order(request):
    """POST /api/orders/  请求体 {"flight_code": "CZ100", "seats": 2}"""
    data = _parse_json(request)
    if not isinstance(data, dict):
        return JsonResponse({"error": "invalid JSON body"}, status=400)

    code = data.get("flight_code")
    seats = data.get("seats")
    # 校验类型：缺字段、类型不对都直接 400，不要交给业务层去猜
    if not isinstance(code, str) or not isinstance(seats, int) or isinstance(seats, bool):
        return JsonResponse({"error": "flight_code (string) and seats (int) are required"}, status=400)

    try:
        order = services.hold_seats(code, seats)
    except BookingError as exc:
        # 业务异常转成 HTTP 状态码：找不到航班 404，其余（库存不足等）400
        status = 404 if str(exc) == "flight not found" else 400
        return JsonResponse({"error": str(exc)}, status=status)
    # 201 Created 表示资源创建成功
    return JsonResponse(_order_json(order), status=201)


@csrf_exempt
@require_POST
def pay_order(request, order_id):
    """POST /api/orders/<id>/pay/ 支付订单。order_id 由 URL 路由按 int 传入。"""
    try:
        order = services.pay_order(order_id)
    except BookingError as exc:
        status = 404 if str(exc) == "order not found" else 400
        return JsonResponse({"error": str(exc)}, status=status)
    return JsonResponse(_order_json(order))


@csrf_exempt
@require_POST
def cancel_order(request, order_id):
    """POST /api/orders/<id>/cancel/ 退票，返回退款金额。"""
    try:
        refund = services.cancel_order(order_id)
    except BookingError as exc:
        status = 404 if str(exc) == "order not found" else 400
        return JsonResponse({"error": str(exc)}, status=status)
    return JsonResponse({"order_id": order_id, "refund": float(refund)})
