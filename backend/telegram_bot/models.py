import secrets

from django.db import models


def generate_webhook_secret() -> str:
    return secrets.token_urlsafe(32)


class TelegramBotSettings(models.Model):
    MODE_WEBHOOK = 'webhook'
    MODE_POLLING = 'polling'
    MODE_CHOICES = [
        (MODE_WEBHOOK, 'Webhook'),
        (MODE_POLLING, 'Long Polling'),
    ]

    bot_token = models.TextField('Токен бота', blank=True, default='')
    bot_username = models.CharField('Username бота (без @)', max_length=100, blank=True, default='')
    manager_chat_ids = models.CharField(
        'Chat ID менеджеров',
        max_length=255,
        blank=True,
        default='',
        help_text='Через запятую, например: 123456789, 987654321',
    )
    public_base_url = models.URLField(
        'Публичный URL сайта',
        blank=True,
        default='',
        help_text='Например: https://catalog.medinamoda.kz',
    )
    webhook_secret = models.CharField(
        'Секрет webhook',
        max_length=128,
        default=generate_webhook_secret,
    )
    bot_mode = models.CharField(
        'Режим работы',
        max_length=20,
        choices=MODE_CHOICES,
        default=MODE_POLLING,
    )
    is_active = models.BooleanField('Бот активен', default=True)
    updated_at = models.DateTimeField('Обновлено', auto_now=True)

    class Meta:
        db_table = 'telegram_settings'
        verbose_name = 'Настройки Telegram-бота'
        verbose_name_plural = 'Настройки Telegram-бота'

    def __str__(self) -> str:
        label = f'@{self.bot_username}' if self.bot_username else 'не настроен'
        return f'Telegram-бот ({label})'

    def save(self, *args, **kwargs):
        self.pk = 1
        if not self.webhook_secret:
            self.webhook_secret = generate_webhook_secret()
        if self.bot_username:
            self.bot_username = self.bot_username.strip().lstrip('@')
        if self.public_base_url:
            self.public_base_url = self.public_base_url.strip().rstrip('/')
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls) -> 'TelegramBotSettings':
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def is_configured(self) -> bool:
        return bool(self.is_active and self.bot_token.strip() and self.bot_username.strip())

    @property
    def masked_token(self) -> str:
        token = self.bot_token.strip()
        if not token:
            return ''
        if ':' in token:
            prefix, secret = token.split(':', 1)
            if len(secret) <= 6:
                return f'{prefix}:***'
            return f'{prefix}:{secret[:2]}***{secret[-3:]}'
        if len(token) <= 6:
            return '***'
        return f'{token[:3]}***{token[-3:]}'

    def get_manager_chat_id_list(self) -> list[str]:
        return [cid.strip() for cid in self.manager_chat_ids.split(',') if cid.strip()]
