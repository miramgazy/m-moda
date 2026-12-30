from django.contrib.auth import get_user_model, login
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from telegram_bot.models import TelegramBotSettings

from .admin_users_views import (
    find_admin_by_telegram_id,
    generate_admin_tokens,
    serialize_admin_user,
)
from .authentication import CustomerJWTAuthentication, generate_customer_tokens
from .models import CustomerProfile, TelegramAuthSession
from .permissions import IsAuthenticatedCustomer
from .serializers import (
    CustomerProfileSerializer,
    ProfileUpdateSerializer,
    TelegramExchangeSerializer,
)

User = get_user_model()


def _issue_session_auth_payload(request, session: TelegramAuthSession) -> tuple[dict, int]:
    profile = None
    if session.telegram_user_id is not None:
        profile = CustomerProfile.objects.filter(
            telegram_user_id=session.telegram_user_id
        ).first()
    if profile is None and session.phone:
        profile = CustomerProfile.objects.filter(phone=session.phone).first()
    if profile is None:
        return {
            'status': 'error',
            'detail': 'Профиль клиента не найден для подтверждённой сессии.',
        }, status.HTTP_400_BAD_REQUEST

    profile.last_login_at = timezone.now()
    profile.save(update_fields=['last_login_at', 'updated_at'])

    tokens = generate_customer_tokens(profile)
    response_payload = {
        'status': TelegramAuthSession.STATUS_VERIFIED,
        'access': tokens['access'],
        'refresh': tokens['refresh'],
        'profile': CustomerProfileSerializer(profile).data,
    }

    # If this Telegram ID is also linked to an active Django admin/manager,
    # grant seamless admin JWT + Django Admin session cookie too.
    staff_user = find_admin_by_telegram_id(profile.telegram_user_id)
    if staff_user is not None:
        staff_user.last_login = timezone.now()
        staff_user.save(update_fields=['last_login'])
        login(request, staff_user, backend='django.contrib.auth.backends.ModelBackend')
        admin_tokens = generate_admin_tokens(staff_user)
        response_payload['admin_access'] = admin_tokens['access']
        response_payload['admin_refresh'] = admin_tokens['refresh']
        response_payload['admin_user'] = serialize_admin_user(staff_user)

    return response_payload, status.HTTP_200_OK


def _consume_verified_session(request, token: str) -> tuple[dict, int]:
    """
    Checks a TelegramAuthSession by polling session_token and atomically consumes it if verified.
    Returns (response_payload, http_status).
    """
    with transaction.atomic():
        session = (
            TelegramAuthSession.objects.select_for_update()
            .filter(session_token=token)
            .first()
        )
        if session is None:
            return {'status': 'not_found', 'detail': 'Сессия входа не найдена.'}, status.HTTP_404_NOT_FOUND

        if session.status == TelegramAuthSession.STATUS_CONSUMED:
            return {
                'status': TelegramAuthSession.STATUS_CONSUMED,
                'detail': 'Сессия входа уже использована.',
            }, status.HTTP_200_OK

        if session.is_expired and session.status != TelegramAuthSession.STATUS_VERIFIED:
            if session.status != TelegramAuthSession.STATUS_EXPIRED:
                session.status = TelegramAuthSession.STATUS_EXPIRED
                session.save(update_fields=['status'])
            return {
                'status': TelegramAuthSession.STATUS_EXPIRED,
                'detail': 'Время сессии входа истекло. Попробуйте снова.',
            }, status.HTTP_200_OK

        if session.status == TelegramAuthSession.STATUS_VERIFIED:
            if session.is_expired:
                session.status = TelegramAuthSession.STATUS_EXPIRED
                session.save(update_fields=['status'])
                return {
                    'status': TelegramAuthSession.STATUS_EXPIRED,
                    'detail': 'Время сессии входа истекло. Попробуйте снова.',
                }, status.HTTP_200_OK

            response_payload, http_status = _issue_session_auth_payload(request, session)
            if http_status == status.HTTP_200_OK:
                session.status = TelegramAuthSession.STATUS_CONSUMED
                session.save(update_fields=['status'])
            return response_payload, http_status

        return {
            'status': session.status,
            'expires_at': session.expires_at.isoformat(),
        }, status.HTTP_200_OK


def _exchange_callback_session(request, token: str) -> tuple[dict, int]:
    """
    Exchanges a one-time callback_token from the Telegram "Return to store" button.
    Works independently of background browser polling so clicking the button in Telegram
    always logs the user in seamlessly, even if the original tab already polled.
    Falls back to session_token consumption for backwards compatibility.
    """
    with transaction.atomic():
        session = (
            TelegramAuthSession.objects.select_for_update()
            .filter(callback_token=token)
            .first()
        )
        if session is not None:
            if session.callback_consumed_at is not None:
                return {
                    'status': TelegramAuthSession.STATUS_CONSUMED,
                    'detail': 'Ссылка для входа уже использована.',
                }, status.HTTP_400_BAD_REQUEST

            if session.is_expired:
                if session.status not in (
                    TelegramAuthSession.STATUS_CONSUMED,
                    TelegramAuthSession.STATUS_EXPIRED,
                ):
                    session.status = TelegramAuthSession.STATUS_EXPIRED
                    session.save(update_fields=['status'])
                return {
                    'status': TelegramAuthSession.STATUS_EXPIRED,
                    'detail': 'Время ссылки для входа истекло. Попробуйте войти снова.',
                }, status.HTTP_400_BAD_REQUEST

            if session.status not in (
                TelegramAuthSession.STATUS_VERIFIED,
                TelegramAuthSession.STATUS_CONSUMED,
            ):
                return {
                    'status': session.status,
                    'detail': 'Авторизация ещё не подтверждена. Поделитесь контактом в боте.',
                }, status.HTTP_400_BAD_REQUEST

            response_payload, http_status = _issue_session_auth_payload(request, session)
            if http_status == status.HTTP_200_OK:
                session.callback_consumed_at = timezone.now()
                session.save(update_fields=['callback_consumed_at'])
            return response_payload, http_status

    payload, http_status = _consume_verified_session(request, token)
    if http_status == status.HTTP_200_OK and payload.get('status') in (
        TelegramAuthSession.STATUS_EXPIRED,
        TelegramAuthSession.STATUS_CONSUMED,
    ):
        return payload, status.HTTP_400_BAD_REQUEST
    return payload, http_status


class TelegramAuthInitView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        bot_settings = TelegramBotSettings.get_solo()
        if not bot_settings.is_configured:
            return Response(
                {'detail': 'Telegram-бот не настроен. Обратитесь к администратору.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        session = TelegramAuthSession.create_session(ttl_minutes=10)
        deep_link = f'https://t.me/{bot_settings.bot_username}?start=auth_{session.session_token}'
        return Response(
            {
                'session_token': session.session_token,
                'deep_link': deep_link,
                'bot_username': bot_settings.bot_username,
                'expires_at': session.expires_at.isoformat(),
            },
            status=status.HTTP_201_CREATED,
        )


class TelegramAuthStatusView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        token = (request.query_params.get('token') or '').strip()
        if not token:
            return Response(
                {'detail': 'Параметр token обязателен.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        payload, http_status = _consume_verified_session(request, token)
        return Response(payload, status=http_status)


class TelegramAuthExchangeView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = TelegramExchangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = serializer.validated_data['token'].strip()

        payload, http_status = _exchange_callback_session(request, token)
        return Response(payload, status=http_status)


class CustomTokenRefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        raw_refresh = (request.data.get('refresh') or '').strip()
        if not raw_refresh:
            return Response(
                {'detail': 'Поле refresh обязательно.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            refresh = RefreshToken(raw_refresh)
        except TokenError:
            return Response(
                {'detail': 'Недействительный или просроченный refresh-токен.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        role = refresh.get('role')
        if role == 'customer':
            customer_id = refresh.get('customer_id')
            if not customer_id or not CustomerProfile.objects.filter(id=customer_id).exists():
                return Response(
                    {'detail': 'Профиль клиента не найден.'},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
        else:
            user_id = refresh.get('user_id')
            if not user_id or not User.objects.filter(id=user_id, is_active=True).exists():
                return Response(
                    {'detail': 'Пользователь не найден.'},
                    status=status.HTTP_401_UNAUTHORIZED,
                )

        return Response(
            {
                'access': str(refresh.access_token),
                'refresh': str(refresh),
            },
            status=status.HTTP_200_OK,
        )


class CustomerMeView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsAuthenticatedCustomer]

    def get(self, request):
        return Response(CustomerProfileSerializer(request.user).data)


class CustomerProfileUpdateView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsAuthenticatedCustomer]

    def put(self, request):
        serializer = ProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        profile: CustomerProfile = request.user
        profile.first_name = data['first_name']
        profile.last_name = data['last_name']
        profile.delivery_type = data['delivery_type']
        profile.delivery_city = data['delivery_city']
        profile.delivery_postal_code = data['delivery_postal_code']
        profile.delivery_address = data['delivery_address']
        profile.onboarding_completed = True
        profile.save()

        return Response(CustomerProfileSerializer(profile).data, status=status.HTTP_200_OK)
