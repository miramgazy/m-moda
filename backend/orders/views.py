from datetime import timedelta
import re

from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from accounts.authentication import CustomerJWTAuthentication
from accounts.permissions import IsAuthenticatedCustomer, IsOnboardedCustomer, IsSuperUser
from telegram_bot.notifications import send_order_shipped_notification

from .models import Order, PrintAgent
from .scanner_views import ORDER_NUMBER_EXTRACT_RE
from .serializers import CreateOrderSerializer, OrderSerializer, PrintAgentSerializer
from .services import create_order_atomic


class AdminOrderStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.STATUS_CHOICES, required=True)


class OrderCreateView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsOnboardedCustomer]

    def post(self, request):
        serializer = CreateOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = create_order_atomic(request.user, serializer.validated_data)
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class MyOrdersListView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsAuthenticatedCustomer]

    def get(self, request):
        orders = (
            Order.objects.filter(customer=request.user)
            .prefetch_related('items')
            .order_by('-created_at')
        )
        return Response(OrderSerializer(orders, many=True).data)


class AdminOrdersListView(APIView):
    """
    Lists orders for Sales Managers and Superadmins in /admin/telegram:
    - defaults to last 30 days (configurable via ?days=30|7|90|all)
    - supports ?status=new|confirmed|shipped|delivered|cancelled
    - supports ?search=... across order_number, customer_phone, customer_name, tracking_number
    """

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get(self, request):
        raw_days = (request.query_params.get('days') or '30').strip().lower()
        base_qs = Order.objects.all()

        days_applied: int | None = 30
        if raw_days in ('all', '0'):
            days_applied = None
        else:
            try:
                days_applied = max(1, min(int(raw_days), 3650))
            except (TypeError, ValueError):
                days_applied = 30

        if days_applied is not None:
            since = timezone.now() - timedelta(days=days_applied)
            base_qs = base_qs.filter(created_at__gte=since)

        # Counts per status across the selected date window (before status/search narrowing)
        counts = {
            'all': 0,
            Order.STATUS_NEW: 0,
            Order.STATUS_CONFIRMED: 0,
            Order.STATUS_SHIPPED: 0,
            Order.STATUS_DELIVERED: 0,
            Order.STATUS_CANCELLED: 0,
        }
        for row in base_qs.values('status').annotate(total=Count('id')):
            st = row['status']
            cnt = row['total']
            counts['all'] += cnt
            if st in counts:
                counts[st] = cnt

        qs = base_qs

        status_param = (request.query_params.get('status') or '').strip().lower()
        valid_statuses = {choice[0] for choice in Order.STATUS_CHOICES}
        if status_param and status_param in valid_statuses:
            qs = qs.filter(status=status_param)

        search = (request.query_params.get('search') or '').strip()
        if search:
            search_q = (
                Q(order_number__icontains=search)
                | Q(customer_name__icontains=search)
                | Q(customer_phone__icontains=search)
                | Q(tracking_number__icontains=search)
            )
            extracted = ORDER_NUMBER_EXTRACT_RE.search(search)
            if extracted:
                search_q |= Q(order_number__iexact=extracted.group(0))

            digits = re.sub(r'\D', '', search)
            if len(digits) >= 4:
                search_q |= Q(customer_phone__icontains=digits)
                if len(digits) == 11 and digits.startswith('8'):
                    search_q |= Q(customer_phone__icontains='+7' + digits[1:])
                elif len(digits) == 10:
                    search_q |= Q(customer_phone__icontains='+7' + digits)

            qs = qs.filter(search_q)

        total_matched = qs.count()
        orders = qs.prefetch_related('items').order_by('-created_at')[:300]

        return Response(
            {
                'days': days_applied,
                'total': total_matched,
                'counts': counts,
                'results': OrderSerializer(orders, many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class AdminOrderStatusUpdateView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def patch(self, request, pk):
        order = (
            Order.objects.filter(pk=pk)
            .select_related('customer')
            .prefetch_related('items')
            .first()
        )
        if order is None:
            return Response({'detail': 'Заказ не найден.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = AdminOrderStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        previous_status = order.status
        new_status = serializer.validated_data['status']
        order.status = new_status
        order.save(update_fields=['status', 'updated_at'])

        telegram_notified = False
        telegram_message = ''
        if new_status == Order.STATUS_SHIPPED and previous_status != Order.STATUS_SHIPPED:
            telegram_notified, telegram_message = send_order_shipped_notification(order)

        payload = OrderSerializer(order).data
        payload['telegram_notified'] = telegram_notified
        payload['telegram_message'] = telegram_message
        return Response(payload, status=status.HTTP_200_OK)


class AdminPrintAgentsListView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser, IsSuperUser]

    def get(self, request):
        agents = PrintAgent.objects.all().order_by('-last_heartbeat_at', 'name')
        return Response(PrintAgentSerializer(agents, many=True).data)
