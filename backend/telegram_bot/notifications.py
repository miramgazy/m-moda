from decimal import Decimal
from html import escape
import logging

from .client import TelegramAPIError, TelegramClient
from .models import TelegramBotSettings

logger = logging.getLogger(__name__)


def _fmt_money(amount: Decimal) -> str:
    return f'{amount:,.0f} ₸'.replace(',', ' ')


def _delivery_label(delivery_type: str) -> str:
    if delivery_type == 'pickup':
        return 'Самовывоз'
    if delivery_type == 'mail':
        return 'Доставка'
    return delivery_type


def _format_items_lines(order) -> str:
    lines = []
    for idx, item in enumerate(order.items.all(), start=1):
        variant_parts = []
        if item.selected_color:
            variant_parts.append(f'цвет: {escape(item.selected_color)}')
        if item.selected_size:
            variant_parts.append(f'размер: {escape(item.selected_size)}')
        variant = f' ({", ".join(variant_parts)})' if variant_parts else ''
        lines.append(
            f'{idx}. <b>{escape(item.product_name)}</b> [{escape(item.product_article)}]{variant}\n'
            f'   {item.quantity} шт. × {_fmt_money(item.product_price)} = <b>{_fmt_money(item.total_price)}</b>'
        )
    return '\n'.join(lines)


def _format_address(order) -> str:
    parts = [p for p in [order.delivery_city, order.delivery_postal_code, order.delivery_address] if p]
    return escape(', '.join(parts)) if parts else 'Не указан'


def build_customer_order_message(order) -> str:
    items_block = _format_items_lines(order)
    return (
        f'🛍️ <b>Спасибо за заказ в MEDINA MODA!</b>\n\n'
        f'📦 Заказ: <b>{escape(order.order_number)}</b>\n\n'
        f'<b>Состав заказа:</b>\n{items_block}\n\n'
        f'🚚 Способ получения: <b>{escape(_delivery_label(order.delivery_type))}</b>\n'
        f'📍 Адрес: {_format_address(order)}\n'
        f'💰 Товары: {_fmt_money(order.items_total)}\n'
        f'🚚 Доставка: {_fmt_money(order.delivery_cost)}\n'
        f'<b>Итого к оплате: {_fmt_money(order.total_amount)}</b>\n\n'
        f'Наш менеджер свяжется с вами в ближайшее время для подтверждения.'
    )


def build_manager_order_message(order) -> str:
    items_block = _format_items_lines(order)
    username = ''
    if order.customer and order.customer.telegram_username:
        username = f' (@{escape(order.customer.telegram_username)})'

    return (
        f'🔔 <b>Новый заказ в MEDINA MODA!</b>\n\n'
        f'📦 Номер: <b>{escape(order.order_number)}</b>\n'
        f'👤 Клиент: <b>{escape(order.customer_name)}</b>{username}\n'
        f'📞 Телефон: <code>{escape(order.customer_phone)}</code>\n\n'
        f'<b>Состав заказа:</b>\n{items_block}\n\n'
        f'🚚 Способ получения: <b>{escape(_delivery_label(order.delivery_type))}</b>\n'
        f'📍 Адрес: {_format_address(order)}\n'
        f'💰 Товары: {_fmt_money(order.items_total)}\n'
        f'🚚 Доставка: {_fmt_money(order.delivery_cost)}\n'
        f'<b>Итого: {_fmt_money(order.total_amount)}</b>'
    )


def send_order_notifications(order, client: TelegramClient | None = None) -> None:
    """
    Sends formatted order notifications to the customer and configured managers.
    Never raises — failures are logged so an already-committed order is never rolled back.
    """
    try:
        bot_settings = TelegramBotSettings.get_solo()
        if not bot_settings.is_active or not bot_settings.bot_token.strip():
            logger.info('Telegram bot is inactive or unconfigured; skipping notifications for %s', order.order_number)
            return

        tg_client = client or TelegramClient(bot_settings.bot_token)

        # 1. Notify customer
        if order.customer and order.customer.telegram_user_id:
            try:
                tg_client.send_message(
                    chat_id=order.customer.telegram_user_id,
                    text=build_customer_order_message(order),
                )
            except TelegramAPIError as exc:
                logger.error(
                    'Failed to notify customer %s for order %s: %s',
                    order.customer.telegram_user_id,
                    order.order_number,
                    exc,
                )

        # 2. Notify managers
        manager_ids = bot_settings.get_manager_chat_id_list()
        if manager_ids:
            manager_text = build_manager_order_message(order)
            for chat_id in manager_ids:
                try:
                    tg_client.send_message(chat_id=chat_id, text=manager_text)
                except TelegramAPIError as exc:
                    logger.error(
                        'Failed to notify manager %s for order %s: %s',
                        chat_id,
                        order.order_number,
                        exc,
                    )
    except Exception as exc:
        logger.exception('Unexpected error while sending Telegram notifications for %s: %s', order.order_number, exc)


def build_tracking_notification_message(order) -> str:
    tracking_code = escape((order.tracking_number or '').strip())
    tracking_url = escape(order.tracking_url)
    return (
        f'📦 <b>Ваш заказ {escape(order.order_number)} отправлен!</b>\n\n'
        f'🔢 Трек-номер: <code>{tracking_code}</code>\n'
        f'Вы можете отслеживать доставку по ссылке:\n'
        f'{tracking_url}'
    )


def send_tracking_notification(order, client: TelegramClient | None = None) -> tuple[bool, str]:
    """
    Sends a Telegram notification to the customer with the Kazpost tracking link.
    Never raises — returns (delivered, detail_message).
    """
    if not order.tracking_number:
        return False, 'Трек-номер не указан.'

    if not order.customer or not order.customer.telegram_user_id:
        return False, 'У клиента не привязан Telegram ID.'

    try:
        bot_settings = TelegramBotSettings.get_solo()
        if not bot_settings.is_active or not bot_settings.bot_token.strip():
            return False, 'Telegram-бот не активен или не настроен.'

        tg_client = client or TelegramClient(bot_settings.bot_token)
        tg_client.send_message(
            chat_id=order.customer.telegram_user_id,
            text=build_tracking_notification_message(order),
            reply_markup={
                'inline_keyboard': [
                    [{'text': '📍 Отследить посылку (post.kz)', 'url': order.tracking_url}]
                ]
            },
        )
        return True, 'Уведомление отправлено клиенту в Telegram.'
    except TelegramAPIError as exc:
        logger.error(
            'Failed to send tracking notification to %s for order %s: %s',
            order.customer.telegram_user_id,
            order.order_number,
            exc,
        )
        return False, f'Ошибка отправки в Telegram: {exc}'
    except Exception as exc:
        logger.exception(
            'Unexpected error while sending tracking notification for %s: %s',
            order.order_number,
            exc,
        )
        return False, 'Не удалось отправить уведомление в Telegram.'
