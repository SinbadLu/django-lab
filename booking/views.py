# -*- coding: utf-8 -*-
"""
视图层：把「HTTP 请求」翻译成「业务调用」，再把结果翻译成「HTTP 响应」。

一个请求的处理链路：
    URL 路由 -> 视图函数 -> 参数校验 -> services 业务层 -> models 读写数据库
                          -> 返回 Response / JsonResponse

这个项目里有两类视图：
  1. 普通 Django 视图：ping、ui_page（返回 HTML 页面）
  2. DRF 视图（@api_view）：航班、订单等 JSON 接口

DRF 的几个装饰器/概念：
  @api_view(["GET", "POST"])     声明这个视图允许哪些 HTTP 方法
  @permission_classes([...])     声明访问权限（AllowAny 公开；IsAuthenticated 必须登录）
  request.query_params           URL 里 ?origin=广州 这种查询参数
  request.data                   POST 请求体解析后的数据（JSON -> dict）
  request.user                   当前登录用户（DRF 用 settings 里的认证类识别出来）
  Response(...)                  会被渲染成 JSON，status 指定 HTTP 状态码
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
    # JsonResponse 会把字典转成 JSON 响应
    return JsonResponse({"status": "ok"})


@login_required
@ensure_csrf_cookie
def ui_page(request):
    """
    GET /ui/：返回带 JS 的机票预订页面。

    @login_required        ：没登录时 302 跳到 LOGIN_URL（/accounts/login/?next=/ui/）
    @ensure_csrf_cookie    ：让浏览器拿到 csrftoken cookie。页面里的 fetch POST 会读这个 cookie，
                             放进 X-CSRFToken 请求头——DRF 的 Session 认证会校验它，防止 CSRF 攻击。
    render(...)            ：去 booking/templates/booking/flights.html 找模板，把 HTML 返回给浏览器。
    """
    return render(request, "booking/flights.html")


@api_view(["GET"])
@permission_classes([AllowAny])
def flight_list(request):
    """GET /api/flights/?origin=广州&destination=北京 —— 查询有余票的航班（公开接口）"""
    # 查询参数：URL 问号后面的 key=value；.get(key, 默认值) 取不到时不报错
    origin = request.query_params.get("origin", "").strip()
    destination = request.query_params.get("destination", "").strip()
    if not origin or not destination:
        return Response({"error": "origin and destination are required"}, status=400)

    # 过滤条件：出发地、目的地相同，且余票大于 0（seats__gt 是 Django 的「大于」查询语法）
    flights = Flight.objects.filter(origin=origin, destination=destination, seats__gt=0)
    # many=True：把多条 Flight 对象一起序列化成列表
    return Response({"items": FlightSerializer(flights, many=True).data})


@api_view(["GET"])
@permission_classes([AllowAny])
def flight_detail(request, code):
    """GET /api/flights/<code>/ —— 单个航班详情（公开接口）；code 来自 URL 路径参数。"""
    try:
        flight = Flight.objects.get(code=code)
    except Flight.DoesNotExist:
        # 查不到 -> 404 Not Found
        return Response({"error": "flight not found"}, status=404)
    # 单条对象直接序列化
    return Response(FlightSerializer(flight).data)


@api_view(["GET"])
@permission_classes([AllowAny])
def flight_seats(request, code):
    """GET /api/flights/<code>/seats/ —— 座位图：总座位、可选座位、已占座位（公开接口）。"""
    try:
        data = services.seat_map(code)
    except BookingError as exc:
        # 座位图只可能是“航班不存在”这一种业务异常
        return Response({"error": str(exc)}, status=404)
    return Response(data)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def orders(request):
    """
    同一个 URL 根据 HTTP 方法做不同的事：
      GET  /api/orders/  查当前登录用户自己的订单列表
      POST /api/orders/  下单，请求体 {"flight_code": "CZ100", "seats": 2}
                         可选 "seat_numbers": ["1A", "1B"] 指定座位；不传则自动分配

    @permission_classes([IsAuthenticated])：没带有效认证信息时，DRF 直接返回 401，
    下面的视图代码根本不会执行。
    """
    if request.method == "GET":
        # request.user.orders 是 Order.user 外键的 related_name 反查
        # select_related("flight")：用 JOIN 一次查出航班，避免每条订单再查一次库（N+1 问题）
        order_qs = request.user.orders.select_related("flight")
        return Response({"items": OrderSerializer(order_qs, many=True).data})

    # ---------- 下面是 POST：下单 ----------
    # request.data 会按 Content-Type 自动解析请求体：
    #   application/json -> dict；表单 -> QueryDict；JSON 格式错误会抛 ParseError
    try:
        data = request.data
    except ParseError:
        return Response({"error": "invalid JSON body"}, status=400)
    if not isinstance(data, dict):
        # 比如发来的是 JSON 数组而不是对象
        return Response({"error": "invalid JSON body"}, status=400)

    code = data.get("flight_code")
    seats = data.get("seats")
    # 校验类型：Bool 是 int 的子类，所以额外排除 True/False，防止被当成 1/0
    if not isinstance(code, str) or not isinstance(seats, int) or isinstance(seats, bool):
        return Response({"error": "flight_code (string) and seats (int) are required"}, status=400)

    # 可选字段：用户在线选中的座位号。不传（或传 null）就由服务层自动分配。
    seat_numbers = data.get("seat_numbers")
    if seat_numbers is not None and not isinstance(seat_numbers, list):
        return Response({"error": "seat_numbers must be a list of seat labels"}, status=400)

    # 业务规则（库存、座位合法性、金额、创建订单）全在 services.hold_seats，这里只负责调用
    try:
        order = services.hold_seats(code, seats, request.user, seat_numbers=seat_numbers)
    except BookingError as exc:
        # 业务异常映射成 HTTP 状态码：找不到航班 404，库存不足/参数问题 400
        status = 404 if str(exc) == "flight not found" else 400
        return Response({"error": str(exc)}, status=status)
    # 201 Created：资源创建成功
    return Response(OrderSerializer(order).data, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def pay_order(request, order_id):
    """POST /api/orders/<id>/pay/ —— 支付自己的订单；order_id 来自 URL，被转成 int。"""
    try:
        # 把当前用户传进去：service 查订单时会带 user 条件，别人的订单查不到
        order = services.pay_order(order_id, request.user)
    except BookingError as exc:
        status = 404 if str(exc) == "order not found" else 400
        return Response({"error": str(exc)}, status=status)
    # 返回更新后的订单（status 已变成 paid）
    return Response(OrderSerializer(order).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cancel_order(request, order_id):
    """POST /api/orders/<id>/cancel/ —— 退自己的订单；返回退款金额。"""
    try:
        refund = services.cancel_order(order_id, request.user)
    except BookingError as exc:
        status = 404 if str(exc) == "order not found" else 400
        return Response({"error": str(exc)}, status=status)
    # refund 可能是 Decimal（数据库金额字段），转成 float 再输出 JSON
    return Response({"order_id": order_id, "refund": float(refund)})
