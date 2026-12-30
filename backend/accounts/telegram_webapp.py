import hashlib
import hmac
import json
import time
from typing import Any
from urllib.parse import parse_qsl


class TelegramWebAppAuthError(Exception):
    pass


def verify_telegram_webapp_init_data(
    init_data: str,
    bot_token: str,
    max_age_seconds: int = 86400,
) -> dict[str, Any]:
    """
    Validates Telegram WebApp initData signature per official Telegram spec:
    https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app

    Returns parsed payload including the 'user' dict when valid.
    Raises TelegramWebAppAuthError on any signature, format, or freshness mismatch.
    """
    raw = (init_data or '').strip()
    token = (bot_token or '').strip()
    if not raw:
        raise TelegramWebAppAuthError(
            'Сканер необходимо открывать через Telegram-бот (отсутствует initData).'
        )
    if not token:
        raise TelegramWebAppAuthError('Telegram-бот не настроен на сервере.')

    pairs = parse_qsl(raw, keep_blank_values=True)
    data_map: dict[str, str] = {}
    received_hash = ''
    for key, value in pairs:
        if key == 'hash':
            received_hash = value
        else:
            data_map[key] = value

    if not received_hash:
        raise TelegramWebAppAuthError('Отсутствует криптографическая подпись Telegram.')

    data_check_string = '\n'.join(f'{k}={data_map[k]}' for k in sorted(data_map.keys()))
    secret_key = hmac.new(b'WebAppData', token.encode('utf-8'), hashlib.sha256).digest()
    expected_hash = hmac.new(
        secret_key,
        data_check_string.encode('utf-8'),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_hash, received_hash):
        raise TelegramWebAppAuthError('Недействительная подпись Telegram WebApp.')

    raw_auth_date = data_map.get('auth_date', '')
    try:
        auth_date = int(raw_auth_date)
    except (TypeError, ValueError) as exc:
        raise TelegramWebAppAuthError('Некорректный формат auth_date.') from exc

    now_ts = int(time.time())
    if max_age_seconds > 0 and (now_ts - auth_date) > max_age_seconds:
        raise TelegramWebAppAuthError(
            'Сессия Telegram Mini App устарела. Закройте сканер и откройте его снова из бота.'
        )

    raw_user = data_map.get('user', '')
    if not raw_user:
        raise TelegramWebAppAuthError('В данных Telegram не найден пользователь.')

    try:
        user_obj = json.loads(raw_user)
    except json.JSONDecodeError as exc:
        raise TelegramWebAppAuthError('Некорректный формат пользователя Telegram.') from exc

    if not isinstance(user_obj, dict) or not user_obj.get('id'):
        raise TelegramWebAppAuthError('Не удалось определить Telegram ID пользователя.')

    return {
        'user': user_obj,
        'auth_date': auth_date,
        'query_id': data_map.get('query_id', ''),
    }
