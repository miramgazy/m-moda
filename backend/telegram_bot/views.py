import hmac
import logging

from django.contrib.auth import authenticate, login
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.admin_users_views import assign_manager_permissions, serialize_admin_user
from accounts.permissions import IsSuperUser

from .client import TelegramAPIError, TelegramClient
from .handler import TelegramBotHandler
from .models import TelegramBotSettings

logger = logging.getLogger(__name__)


class AdminLoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=True, allow_blank=False)
    password = serializers.CharField(required=True, allow_blank=False, write_only=True)


class TelegramSettingsUpdateSerializer(serializers.Serializer):
    bot_token = serializers.CharField(required=False, allow_blank=True)
    bot_username = serializers.CharField(max_length=100, required=False, allow_blank=True)
    manager_chat_ids = serializers.CharField(max_length=255, required=False, allow_blank=True)
    public_base_url = serializers.CharField(max_length=255, required=False, allow_blank=True)
    bot_mode = serializers.ChoiceField(
        choices=TelegramBotSettings.MODE_CHOICES,
        required=False,
    )
    is_active = serializers.BooleanField(required=False)


def serialize_bot_settings(settings_obj: TelegramBotSettings) -> dict:
    webhook_url = ''
    if settings_obj.public_base_url:
        webhook_url = f'{settings_obj.public_base_url.rstrip("/")}/api/telegram/webhook/'
    return {
        'has_token': bool(settings_obj.bot_token.strip()),
        'masked_token': settings_obj.masked_token,
        'bot_username': settings_obj.bot_username,
        'manager_chat_ids': settings_obj.manager_chat_ids,
        'public_base_url': settings_obj.public_base_url,
        'bot_mode': settings_obj.bot_mode,
        'is_active': settings_obj.is_active,
        'is_configured': settings_obj.is_configured,
        'webhook_url': webhook_url,
        'updated_at': settings_obj.updated_at.isoformat() if settings_obj.updated_at else None,
    }


class TelegramWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        bot_settings = TelegramBotSettings.get_solo()
        secret_header = request.headers.get('X-Telegram-Bot-Api-Secret-Token', '')
        expected_secret = bot_settings.webhook_secret or ''

        if not expected_secret or not hmac.compare_digest(secret_header, expected_secret):
            return Response(
                {'detail': 'Неверный секретный токен webhook.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not bot_settings.is_active or not bot_settings.bot_token.strip():
            return Response({'ok': True, 'ignored': 'bot_inactive'}, status=status.HTTP_200_OK)

        try:
            handler = TelegramBotHandler(bot_settings)
            handler.handle_update(request.data)
        except Exception:
            logger.exception('Unhandled error while processing Telegram webhook update')

        return Response({'ok': True}, status=status.HTTP_200_OK)


class AdminAuthLoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = AdminLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        username = serializer.validated_data['username']
        password = serializer.validated_data['password']

        user = authenticate(request=request, username=username, password=password)
        if user is None or not user.is_active or not user.is_staff:
            return Response(
                {'detail': 'Неверные учётные данные или недостаточно прав администратора.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.is_superuser:
            assign_manager_permissions(user)

        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        refresh = RefreshToken.for_user(user)
        refresh['role'] = 'admin'
        return Response(
            {
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': serialize_admin_user(user),
            },
            status=status.HTTP_200_OK,
        )


class AdminTelegramSettingsView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser, IsSuperUser]

    def get(self, request):
        bot_settings = TelegramBotSettings.get_solo()
        return Response(serialize_bot_settings(bot_settings), status=status.HTTP_200_OK)

    def put(self, request):
        serializer = TelegramSettingsUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        bot_settings = TelegramBotSettings.get_solo()

        incoming_token = (data.get('bot_token') or '').strip()
        effective_token = incoming_token or bot_settings.bot_token.strip()
        new_mode = data.get('bot_mode', bot_settings.bot_mode)
        new_public_url = (
            data['public_base_url'].strip().rstrip('/')
            if 'public_base_url' in data
            else bot_settings.public_base_url
        )
        new_username = (
            data['bot_username'].strip().lstrip('@')
            if 'bot_username' in data
            else bot_settings.bot_username
        )
        new_is_active = data.get('is_active', bot_settings.is_active)

        if new_mode == TelegramBotSettings.MODE_WEBHOOK and effective_token and new_is_active:
            if not new_public_url.startswith('https://'):
                return Response(
                    {
                        'detail': 'Для режима Webhook необходимо указать публичный HTTPS URL (например https://catalog.medinamoda.kz).'
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        bot_info = None
        webhook_status = None

        if effective_token and (incoming_token or new_is_active):
            client = TelegramClient(effective_token)
            try:
                bot_info = client.get_me()
            except TelegramAPIError as exc:
                return Response(
                    {'detail': f'Не удалось подключиться к Telegram-боту: {exc}'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if not new_username and isinstance(bot_info, dict) and bot_info.get('username'):
                new_username = bot_info['username']

            # Ensure webhook_secret exists before calling setWebhook
            if not bot_settings.webhook_secret:
                bot_settings.save()

            if new_is_active:
                try:
                    if new_mode == TelegramBotSettings.MODE_WEBHOOK:
                        webhook_url = f'{new_public_url}/api/telegram/webhook/'
                        client.set_webhook(
                            url=webhook_url,
                            secret_token=bot_settings.webhook_secret,
                        )
                        webhook_status = f'Webhook установлен: {webhook_url}'
                    else:
                        client.delete_webhook(drop_pending_updates=False)
                        webhook_status = 'Webhook удалён, включён режим Long Polling'
                except TelegramAPIError as exc:
                    return Response(
                        {'detail': f'Токен корректен, но не удалось применить режим бота: {exc}'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

        if incoming_token:
            bot_settings.bot_token = incoming_token
        bot_settings.bot_username = new_username
        if 'manager_chat_ids' in data:
            bot_settings.manager_chat_ids = data['manager_chat_ids'].strip()
        bot_settings.public_base_url = new_public_url
        bot_settings.bot_mode = new_mode
        bot_settings.is_active = new_is_active
        bot_settings.save()

        payload = serialize_bot_settings(bot_settings)
        payload['bot_info'] = bot_info
        payload['webhook_status'] = webhook_status
        return Response(payload, status=status.HTTP_200_OK)


class AdminTelegramTestView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser, IsSuperUser]

    def post(self, request):
        bot_settings = TelegramBotSettings.get_solo()
        if not bot_settings.bot_token.strip():
            return Response(
                {'detail': 'Сначала сохраните токен Telegram-бота.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        client = TelegramClient(bot_settings.bot_token)
        try:
            bot_info = client.get_me()
        except TelegramAPIError as exc:
            return Response(
                {'detail': f'Ошибка проверки бота (getMe): {exc}'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        manager_results = []
        manager_ids = bot_settings.get_manager_chat_id_list()
        for chat_id in manager_ids:
            try:
                client.send_message(
                    chat_id=chat_id,
                    text=(
                        '✅ <b>Тестовое сообщение MEDINA MODA</b>\n'
                        'Подключение Telegram-бота работает корректно. '
                        'Сюда будут приходить уведомления о новых заказах.'
                    ),
                )
                manager_results.append({'chat_id': chat_id, 'ok': True})
            except TelegramAPIError as exc:
                manager_results.append({'chat_id': chat_id, 'ok': False, 'error': str(exc)})

        return Response(
            {
                'ok': True,
                'bot': {
                    'id': bot_info.get('id'),
                    'username': bot_info.get('username'),
                    'first_name': bot_info.get('first_name'),
                },
                'managers': manager_results,
            },
            status=status.HTTP_200_OK,
        )
