import logging
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from telegram_bot.client import TelegramAPIError, TelegramClient
from telegram_bot.handler import TelegramBotHandler
from telegram_bot.models import TelegramBotSettings

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Запускает Telegram-бота в режиме Long Polling (автоматически подхватывает смену токена из БД).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--poll-timeout',
            type=int,
            default=20,
            help='Таймаут long-polling запроса getUpdates в секундах (по умолчанию 20).',
        )
        parser.add_argument(
            '--idle-sleep',
            type=float,
            default=5.0,
            help='Пауза ожидания при неактивном или ненастроенном боте (секунды).',
        )

    def handle(self, *args, **options):
        poll_timeout = options['poll_timeout']
        idle_sleep = options['idle_sleep']

        offset: int | None = None
        active_token: str = ''
        client: TelegramClient | None = None

        self.stdout.write(self.style.SUCCESS('Запущен воркер Telegram-бота (Long Polling)...'))

        while True:
            close_old_connections()
            try:
                bot_settings = TelegramBotSettings.get_solo()
            except Exception as exc:
                logger.error('Ошибка чтения настроек Telegram-бота из БД: %s', exc)
                time.sleep(idle_sleep)
                continue

            token = bot_settings.bot_token.strip()
            if (
                not bot_settings.is_active
                or not token
                or bot_settings.bot_mode != TelegramBotSettings.MODE_POLLING
            ):
                if active_token:
                    logger.info('Бот приостановлен или переведён в режим Webhook. Ожидание...')
                    active_token = ''
                    client = None
                    offset = None
                time.sleep(idle_sleep)
                continue

            if token != active_token or client is None:
                logger.info('Подключение Telegram-бота (@%s) в режиме polling...', bot_settings.bot_username or '?')
                client = TelegramClient(token)
                try:
                    client.delete_webhook(drop_pending_updates=False)
                except TelegramAPIError as exc:
                    logger.warning('Не удалось удалить webhook перед polling: %s', exc)
                active_token = token
                offset = None

            try:
                updates = client.get_updates(offset=offset, timeout=poll_timeout)
            except TelegramAPIError as exc:
                logger.error('Ошибка getUpdates: %s', exc)
                time.sleep(idle_sleep)
                continue
            except Exception as exc:
                logger.exception('Неожиданная ошибка getUpdates: %s', exc)
                time.sleep(idle_sleep)
                continue

            if updates:
                handler = TelegramBotHandler(settings_obj=bot_settings, client=client)
                for update in updates:
                    update_id = update.get('update_id')
                    if isinstance(update_id, int):
                        offset = update_id + 1
                    try:
                        handler.handle_update(update)
                    except Exception:
                        logger.exception('Ошибка обработки update %s', update_id)
