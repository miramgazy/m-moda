from django.contrib import admin, messages
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from .client import TelegramAPIError, TelegramClient
from .models import TelegramBotSettings


@admin.register(TelegramBotSettings)
class TelegramBotSettingsAdmin(ModelAdmin):
    list_display = (
        'bot_display',
        'token_status',
        'bot_mode',
        'is_active',
        'manager_chat_ids',
        'public_base_url',
        'updated_at',
    )
    readonly_fields = ('updated_at',)
    actions = ['apply_bot_connection']
    fieldsets = (
        (
            'Подключение Telegram-бота',
            {
                'fields': ('bot_token', 'bot_username', 'bot_mode', 'is_active'),
                'description': (
                    'Укажите токен от @BotFather и имя бота (без @). '
                    'Если оставить username пустым, он подтянется автоматически при проверке подключения.'
                ),
            },
        ),
        (
            'Уведомления и Webhook',
            {
                'fields': ('manager_chat_ids', 'public_base_url', 'webhook_secret', 'updated_at'),
            },
        ),
    )

    def changelist_view(self, request, extra_context=None):
        # Always ensure singleton record exists so admin sees it immediately without clicking "+ Add"
        TelegramBotSettings.get_solo()
        return super().changelist_view(request, extra_context=extra_context)

    def has_add_permission(self, request):
        return not TelegramBotSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description='Бот')
    def bot_display(self, obj: TelegramBotSettings):
        if obj.bot_username:
            return f'@{obj.bot_username}'
        return 'Telegram-бот (нажмите для настройки)'

    @admin.display(description='Токен')
    def token_status(self, obj: TelegramBotSettings):
        if obj.bot_token.strip():
            return format_html(
                '<span style="color:#15803d;font-weight:600;">Задан ({})</span>',
                obj.masked_token,
            )
        return format_html('<span style="color:#b91c1c;font-weight:600;">Не задан</span>')

    @admin.action(description='Проверить токен (getMe) и применить режим Webhook/Polling')
    def apply_bot_connection(self, request, queryset):
        for obj in queryset:
            token = obj.bot_token.strip()
            if not token:
                self.message_user(request, 'Сначала введите токен бота.', level=messages.ERROR)
                continue

            client = TelegramClient(token)
            try:
                info = client.get_me()
                if not obj.bot_username and isinstance(info, dict) and info.get('username'):
                    obj.bot_username = info['username']
                    obj.save()

                if obj.bot_mode == TelegramBotSettings.MODE_WEBHOOK:
                    if not obj.public_base_url.startswith('https://'):
                        self.message_user(
                            request,
                            'Для Webhook нужен HTTPS public_base_url (например https://catalog.medinamoda.kz).',
                            level=messages.ERROR,
                        )
                        continue
                    webhook_url = f'{obj.public_base_url.rstrip("/")}/api/telegram/webhook/'
                    client.set_webhook(url=webhook_url, secret_token=obj.webhook_secret)
                    self.message_user(
                        request,
                        f'Бот @{obj.bot_username} подключён. Webhook установлен: {webhook_url}',
                        level=messages.SUCCESS,
                    )
                else:
                    client.delete_webhook(drop_pending_updates=False)
                    self.message_user(
                        request,
                        f'Бот @{obj.bot_username} проверен (режим Long Polling).',
                        level=messages.SUCCESS,
                    )
            except TelegramAPIError as exc:
                self.message_user(request, f'Ошибка Telegram API: {exc}', level=messages.ERROR)
