import re

from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from accounts.admin_users_views import (
    assign_manager_permissions,
    find_admin_by_telegram_id,
    generate_admin_tokens,
    serialize_admin_user,
)
from accounts.telegram_webapp import (
    TelegramWebAppAuthError,
    verify_telegram_webapp_init_data,
)
from telegram_bot.models import TelegramBotSettings
from telegram_bot.notifications import send_tracking_notification

from .models import Order
from .serializers import OrderSerializer

TRACKING_CLEAN_RE = re.compile(r'\s+')
ORDER_NUMBER_EXTRACT_RE = re.compile(r'MM-\d{8}-[A-Z0-9]+', re.IGNORECASE)


def _find_order_from_scan(raw_code: str) -> tuple[Order | None, str]:
    cleaned = (raw_code or '').strip()
    if not cleaned:
        return None, ''

    order = (
        Order.objects.filter(order_number__iexact=cleaned)
        .select_related('customer')
        .prefetch_related('items')
        .first()
    )
    if order is not None:
        return order, cleaned

    match = ORDER_NUMBER_EXTRACT_RE.search(cleaned)
    if match:
        extracted = match.group(0).upper()
        order = (
            Order.objects.filter(order_number__iexact=extracted)
            .select_related('customer')
            .prefetch_related('items')
            .first()
        )
        if order is not None:
            return order, extracted

    return None, cleaned


class ScannerAuthSerializer(serializers.Serializer):
    init_data = serializers.CharField(required=True, allow_blank=False)


class ScannerAssignTrackingSerializer(serializers.Serializer):
    order_number = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    tracking_number = serializers.CharField(max_length=100, required=True, allow_blank=False)


class ScannerAuthView(APIView):
    """
    Authenticates a Telegram Mini App user for /scanner/.
    Validates Telegram initData HMAC-SHA256 signature and verifies that
    the Telegram user is an active Sales Manager or Superadmin.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = ScannerAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        bot_settings = TelegramBotSettings.get_solo()
        if not bot_settings.is_active or not bot_settings.bot_token.strip():
            return Response(
                {'detail': 'Telegram-бот не настроен на сервере.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        try:
            verified = verify_telegram_webapp_init_data(
                serializer.validated_data['init_data'],
                bot_settings.bot_token,
            )
        except TelegramWebAppAuthError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_403_FORBIDDEN)

        tg_user = verified['user']
        tg_user_id = tg_user.get('id')

        staff_user = find_admin_by_telegram_id(tg_user_id)
        if staff_user is None:
            return Response(
                {
                    'detail': (
                        f'Доступ запрещён: ваш Telegram ID ({tg_user_id}) не привязан ни к одному '
                        'активному менеджеру продаж или администратору.'
                    ),
                    'telegram_user_id': tg_user_id,
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if not staff_user.is_superuser:
            assign_manager_permissions(staff_user)

        staff_user.last_login = timezone.now()
        staff_user.save(update_fields=['last_login'])

        tokens = generate_admin_tokens(staff_user)
        return Response(
            {
                'access': tokens['access'],
                'refresh': tokens['refresh'],
                'user': serialize_admin_user(staff_user),
            },
            status=status.HTTP_200_OK,
        )


class ScannerOrderLookupView(APIView):
    """
    Step 1 of scanning: look up an order by its scanned QR / barcode order_number.
    """

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get(self, request, order_number: str = ''):
        raw_code = order_number or request.query_params.get('code') or ''
        cleaned = raw_code.strip()
        if not cleaned:
            return Response(
                {'detail': 'Укажите номер заказа.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order, display_code = _find_order_from_scan(cleaned)
        if order is None:
            short = display_code if len(display_code) <= 60 else display_code[:57] + '…'
            return Response(
                {
                    'detail': (
                        f'Заказ «{short}» не найден. '
                        'Убедитесь, что вы сканируете QR-код заказа (MM-...).'
                    )
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        data = OrderSerializer(order).data
        data['has_customer_telegram'] = bool(order.customer and order.customer.telegram_user_id)
        return Response(data, status=status.HTTP_200_OK)


class ScannerAssignTrackingView(APIView):
    """
    Step 2 of scanning: assign scanned tracking number to an order,
    automatically mark it as 'shipped', and notify the customer in Telegram
    with a post.kz tracking link.
    """

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def post(self, request, order_number: str = ''):
        serializer = ScannerAssignTrackingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        cleaned_order = (order_number or serializer.validated_data.get('order_number') or '').strip()
        order, _ = _find_order_from_scan(cleaned_order)
        if order is None:
            return Response(
                {'detail': f'Заказ «{cleaned_order}» не найден.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        if order.status == Order.STATUS_CANCELLED:
            return Response(
                {'detail': f'Заказ {order.order_number} отменён — присвоить трек-номер нельзя.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_tracking = serializer.validated_data['tracking_number']
        tracking = TRACKING_CLEAN_RE.sub('', raw_tracking).upper()

        if len(tracking) < 5:
            return Response(
                {'detail': 'Трек-номер слишком короткий (минимум 5 символов).'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if tracking == order.order_number.upper() or tracking.startswith('MM-'):
            return Response(
                {
                    'detail': (
                        'Отсканирован номер заказа вместо трек-кода посылки. '
                        'Пожалуйста, отсканируйте штрихкод трек-номера (например, AP083440484KZ).'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        order.tracking_number = tracking
        order.tracking_assigned_at = timezone.now()
        order.tracking_assigned_by = request.user
        update_fields = [
            'tracking_number',
            'tracking_assigned_at',
            'tracking_assigned_by',
            'updated_at',
        ]
        if order.status != Order.STATUS_DELIVERED:
            order.status = Order.STATUS_SHIPPED
            update_fields.append('status')

        order.save(update_fields=update_fields)

        delivered, tg_detail = send_tracking_notification(order)

        payload = OrderSerializer(order).data
        payload['telegram_notified'] = delivered
        payload['telegram_message'] = tg_detail
        return Response(payload, status=status.HTTP_200_OK)
