import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class TelegramAPIError(Exception):
    def __init__(self, message: str, status_code: int | None = None, payload: dict | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload or {}


class TelegramClient:
    BASE_URL = 'https://api.telegram.org'

    def __init__(self, bot_token: str, timeout: float = 15.0):
        self.bot_token = (bot_token or '').strip()
        self.timeout = timeout

    def _endpoint(self, method: str) -> str:
        return f'{self.BASE_URL}/bot{self.bot_token}/{method}'

    def _request(
        self,
        method: str,
        payload: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> Any:
        if not self.bot_token:
            raise TelegramAPIError('Не задан токен Telegram-бота.')

        url = self._endpoint(method)
        try:
            with httpx.Client(timeout=timeout or self.timeout) as client:
                response = client.post(url, json=payload or {})
        except httpx.HTTPError as exc:
            raise TelegramAPIError(f'Ошибка сети при обращении к Telegram API ({method}): {exc}') from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise TelegramAPIError(
                f'Некорректный ответ Telegram API ({method}): HTTP {response.status_code}',
                status_code=response.status_code,
            ) from exc

        if not response.is_success or not data.get('ok'):
            description = data.get('description') or f'HTTP {response.status_code}'
            raise TelegramAPIError(
                f'Telegram API ошибка ({method}): {description}',
                status_code=response.status_code,
                payload=data,
            )

        return data.get('result')

    def get_me(self) -> dict[str, Any]:
        return self._request('getMe')

    def set_webhook(self, url: str, secret_token: str = '') -> Any:
        payload: dict[str, Any] = {
            'url': url,
            'allowed_updates': ['message'],
        }
        if secret_token:
            payload['secret_token'] = secret_token
        return self._request('setWebhook', payload)

    def delete_webhook(self, drop_pending_updates: bool = False) -> Any:
        return self._request(
            'deleteWebhook',
            {'drop_pending_updates': drop_pending_updates},
        )

    def send_message(
        self,
        chat_id: int | str,
        text: str,
        reply_markup: dict[str, Any] | None = None,
        parse_mode: str = 'HTML',
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            'chat_id': chat_id,
            'text': text,
            'parse_mode': parse_mode,
        }
        if reply_markup is not None:
            payload['reply_markup'] = reply_markup
        return self._request('sendMessage', payload)

    def get_updates(self, offset: int | None = None, timeout: int = 25) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            'timeout': timeout,
            'allowed_updates': ['message'],
        }
        if offset is not None:
            payload['offset'] = offset
        result = self._request('getUpdates', payload, timeout=timeout + 10.0)
        return result if isinstance(result, list) else []
