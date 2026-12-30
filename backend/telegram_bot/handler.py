from html import escape
import logging
import re
from typing import Any

from django.db import transaction
from django.utils import timezone

from accounts.admin_users_views import find_admin_by_telegram_id
from accounts.models import CustomerProfile, TelegramAuthSession

from .client import TelegramAPIError, TelegramClient
from .models import TelegramBotSettings

logger = logging.getLogger(__name__)


def normalize_phone(raw_phone: str) -> str:
    """
    Normalizes phone numbers to +<digits>.
    If 11 digits starting with '8', replaces leading '8' with '+7'.
    """
    digits = re.sub(r'\D', '', raw_phone or '')
    if not digits:
        return ''
    if len(digits) == 11 and digits.startswith('8'):
        return '+7' + digits[1:]
    return '+' + digits


class TelegramBotHandler:
    def __init__(
        self,
        settings_obj: TelegramBotSettings | None = None,
        client: TelegramClient | None = None,
    ):
        self.settings_obj = settings_obj or TelegramBotSettings.get_solo()
        self.client = client or TelegramClient(self.settings_obj.bot_token)

    def _safe_send(
        self,
        chat_id: int | str,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> None:
        try:
            self.client.send_message(chat_id=chat_id, text=text, reply_markup=reply_markup)
        except TelegramAPIError as exc:
            logger.error('Failed to send Telegram message to %s: %s', chat_id, exc)

    def handle_update(self, update: dict[str, Any]) -> None:
        if not isinstance(update, dict):
            return

        message = update.get('message')
        if not isinstance(message, dict):
            return

        chat = message.get('chat') or {}
        chat_id = chat.get('id')
        from_user = message.get('from') or {}
        if chat_id is None:
            return

        if message.get('contact'):
            self._handle_contact(chat_id, from_user, message['contact'])
            return

        text = (message.get('text') or '').strip()
        if not text:
            return

        if text.startswith('/start'):
            self._handle_start(chat_id, from_user, text)
        elif text.startswith('/scanner'):
            self._handle_scanner(chat_id, from_user)
        elif text.startswith('/myid'):
            self._handle_myid(chat_id)

    def _handle_myid(self, chat_id: int | str) -> None:
        self._safe_send(
            chat_id,
            f'Ваш Telegram Chat ID: <code>{escape(str(chat_id))}</code>',
        )

    def _scanner_web_app_url(self) -> str:
        base_url = (self.settings_obj.public_base_url or '').strip().rstrip('/')
        if not base_url.startswith('https://'):
            return ''
        return f'{base_url}/scanner/'

    def _handle_scanner(self, chat_id: int | str, from_user: dict[str, Any]) -> None:
        from_user_id = from_user.get('id')
        staff_user = find_admin_by_telegram_id(from_user_id)
        if staff_user is None:
            self._safe_send(
                chat_id,
                (
                    '⛔ <b>Доступ запрещён.</b>\n\n'
                    'Запускать сканер заказов могут только менеджеры продаж и администраторы.\n'
                    f'Ваш Telegram ID: <code>{escape(str(from_user_id or chat_id))}</code> — '
                    'передайте его руководителю для привязки в панели администратора.'
                ),
            )
            return

        scanner_url = self._scanner_web_app_url()
        if not scanner_url:
            self._safe_send(
                chat_id,
                '⚠️ Публичный HTTPS URL сайта не настроен в параметрах Telegram-бота.',
            )
            return

        role_label = 'Суперадмин' if staff_user.is_superuser else 'Менеджер продаж'
        self._safe_send(
            chat_id,
            (
                f'📷 <b>Сканер заказов MEDINA MODA</b>\n'
                f'Сотрудник: <b>{escape(staff_user.username)}</b> ({role_label})\n\n'
                'Нажмите кнопку ниже, чтобы отсканировать QR-код заказа и присвоить трек-номер:'
            ),
            reply_markup={
                'inline_keyboard': [
                    [{'text': '📷 Открыть сканер заказов', 'web_app': {'url': scanner_url}}]
                ]
            },
        )

    def _handle_start(self, chat_id: int | str, from_user: dict[str, Any], text: str) -> None:
        parts = text.split(maxsplit=1)
        payload = parts[1].strip() if len(parts) > 1 else ''

        if not payload.startswith('auth_'):
            base_url = (self.settings_obj.public_base_url or '').strip().rstrip('/')
            staff_user = find_admin_by_telegram_id(from_user.get('id'))
            greeting = (
                '👋 Добро пожаловать в <b>MEDINA MODA (MMODA)</b>!\n\n'
                'Для входа в личный кабинет откройте сайт магазина и нажмите '
                '<b>«Войти через Telegram»</b>.'
            )
            keyboard = []
            if base_url and base_url.startswith('https://'):
                keyboard.append([{'text': '🛍️ Открыть каталог', 'url': base_url}])
                if staff_user is not None:
                    keyboard.append(
                        [
                            {
                                'text': '📷 Открыть сканер заказов',
                                'web_app': {'url': f'{base_url}/scanner/'},
                            }
                        ]
                    )
            markup = {'inline_keyboard': keyboard} if keyboard else None
            self._safe_send(chat_id, greeting, reply_markup=markup)
            return

        session_token = payload[len('auth_'):].strip()
        session = TelegramAuthSession.objects.filter(session_token=session_token).first()

        if (
            session is None
            or session.is_expired
            or session.status
            not in (
                TelegramAuthSession.STATUS_PENDING,
                TelegramAuthSession.STATUS_AWAITING_CONTACT,
            )
        ):
            if session is not None and session.is_expired and session.status not in (
                TelegramAuthSession.STATUS_CONSUMED,
                TelegramAuthSession.STATUS_EXPIRED,
            ):
                session.status = TelegramAuthSession.STATUS_EXPIRED
                session.save(update_fields=['status'])

            self._safe_send(
                chat_id,
                'Ссылка для входа устарела. Вернитесь на сайт и нажмите «Войти через Telegram» снова.',
            )
            return

        session.telegram_user_id = from_user.get('id')
        session.telegram_username = (from_user.get('username') or '')[:100]
        session.telegram_first_name = (from_user.get('first_name') or '')[:100]
        session.telegram_last_name = (from_user.get('last_name') or '')[:100]
        session.status = TelegramAuthSession.STATUS_AWAITING_CONTACT
        session.save(
            update_fields=[
                'telegram_user_id',
                'telegram_username',
                'telegram_first_name',
                'telegram_last_name',
                'status',
            ]
        )

        self._safe_send(
            chat_id,
            (
                '👋 Добро пожаловать в <b>MEDINA MODA</b>!\n'
                'Нажмите кнопку <b>«📱 Поделиться контактом»</b> внизу экрана, '
                'чтобы подтвердить номер телефона и продолжить вход.'
            ),
            reply_markup={
                'keyboard': [
                    [{'text': '📱 Поделиться контактом', 'request_contact': True}]
                ],
                'resize_keyboard': True,
                'one_time_keyboard': True,
            },
        )

    def _handle_contact(
        self,
        chat_id: int | str,
        from_user: dict[str, Any],
        contact: dict[str, Any],
    ) -> None:
        from_user_id = from_user.get('id')
        contact_user_id = contact.get('user_id')

        if from_user_id is None or contact_user_id != from_user_id:
            self._safe_send(
                chat_id,
                '⚠️ Пожалуйста, отправьте именно свой номер телефона через кнопку внизу экрана.',
            )
            return

        phone = normalize_phone(contact.get('phone_number') or '')
        if not phone:
            self._safe_send(
                chat_id,
                '⚠️ Не удалось распознать номер телефона. Попробуйте нажать кнопку ещё раз.',
            )
            return

        now = timezone.now()
        with transaction.atomic():
            session = (
                TelegramAuthSession.objects.select_for_update()
                .filter(
                    telegram_user_id=from_user_id,
                    status=TelegramAuthSession.STATUS_AWAITING_CONTACT,
                    expires_at__gt=now,
                )
                .order_by('-created_at')
                .first()
            )
            if session is None:
                self._safe_send(
                    chat_id,
                    'Ссылка для входа устарела. Вернитесь на сайт и нажмите «Войти через Telegram» снова.',
                    reply_markup={'remove_keyboard': True},
                )
                return

            username = (from_user.get('username') or session.telegram_username or '')[:100]
            tg_first_name = (
                from_user.get('first_name')
                or contact.get('first_name')
                or session.telegram_first_name
                or ''
            )[:100]
            tg_last_name = (
                from_user.get('last_name')
                or contact.get('last_name')
                or session.telegram_last_name
                or ''
            )[:100]

            profile = CustomerProfile.objects.filter(telegram_user_id=from_user_id).first()
            if profile is None:
                profile = CustomerProfile.objects.filter(phone=phone).first()

            if profile is None:
                CustomerProfile.objects.create(
                    telegram_user_id=from_user_id,
                    telegram_username=username,
                    phone=phone,
                    first_name=tg_first_name,
                    last_name=tg_last_name,
                    onboarding_completed=False,
                )
            else:
                updated_fields = ['updated_at']
                if profile.telegram_user_id != from_user_id:
                    profile.telegram_user_id = from_user_id
                    updated_fields.append('telegram_user_id')
                if username and profile.telegram_username != username:
                    profile.telegram_username = username
                    updated_fields.append('telegram_username')
                if (
                    profile.phone != phone
                    and not CustomerProfile.objects.filter(phone=phone).exclude(pk=profile.pk).exists()
                ):
                    profile.phone = phone
                    updated_fields.append('phone')
                if not profile.onboarding_completed:
                    if not profile.first_name and tg_first_name:
                        profile.first_name = tg_first_name
                        updated_fields.append('first_name')
                    if not profile.last_name and tg_last_name:
                        profile.last_name = tg_last_name
                        updated_fields.append('last_name')
                profile.save(update_fields=updated_fields)

            session.phone = phone
            session.status = TelegramAuthSession.STATUS_VERIFIED
            session.verified_at = now
            session.callback_token = TelegramAuthSession.generate_token()
            session.save(update_fields=['phone', 'status', 'verified_at', 'callback_token'])

        self._safe_send(
            chat_id,
            (
                f'✅ Номер телефона <b>{escape(phone)}</b> подтверждён! '
                'Вернитесь в браузер для завершения входа.'
            ),
            reply_markup={'remove_keyboard': True},
        )

        public_base_url = (self.settings_obj.public_base_url or '').strip().rstrip('/')
        if public_base_url.startswith('https://'):
            return_token = session.callback_token or session.session_token
            callback_url = f'{public_base_url}/auth/callback?token={return_token}'
            self._safe_send(
                chat_id,
                'Или нажмите кнопку ниже, чтобы сразу открыть магазин:',
                reply_markup={
                    'inline_keyboard': [
                        [{'text': '🛍️ Вернуться в магазин', 'url': callback_url}]
                    ]
                },
            )
