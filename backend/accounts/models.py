from datetime import timedelta
import secrets
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class CustomerProfile(models.Model):
    DELIVERY_PICKUP = 'pickup'
    DELIVERY_MAIL = 'mail'
    DELIVERY_TYPE_CHOICES = [
        (DELIVERY_PICKUP, 'Самовывоз'),
        (DELIVERY_MAIL, 'Доставка'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    telegram_user_id = models.BigIntegerField('Telegram User ID', unique=True, db_index=True)
    telegram_username = models.CharField('Telegram @username', max_length=100, blank=True, default='')
    phone = models.CharField('Телефон', max_length=25, unique=True, db_index=True)
    first_name = models.CharField('Имя', max_length=100, blank=True, default='')
    last_name = models.CharField('Фамилия', max_length=100, blank=True, default='')
    delivery_type = models.CharField(
        'Способ доставки по умолчанию',
        max_length=20,
        choices=DELIVERY_TYPE_CHOICES,
        default=DELIVERY_MAIL,
    )
    delivery_city = models.CharField('Город', max_length=100, blank=True, default='')
    delivery_postal_code = models.CharField('Почтовый индекс', max_length=20, blank=True, default='')
    delivery_address = models.TextField('Адрес доставки', blank=True, default='')
    onboarding_completed = models.BooleanField('Онбординг завершён', default=False)
    created_at = models.DateTimeField('Создан', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлён', auto_now=True)
    last_login_at = models.DateTimeField('Последний вход', null=True, blank=True)

    class Meta:
        db_table = 'customer_profiles'
        ordering = ['-created_at']
        verbose_name = 'Профиль клиента'
        verbose_name_plural = 'Профили клиентов'

    def __str__(self) -> str:
        name = self.full_name
        if name:
            return f'{name} ({self.phone})'
        return self.phone

    @property
    def full_name(self) -> str:
        return f'{self.first_name} {self.last_name}'.strip()

    # Compatibility properties for DRF request.user
    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False

    @property
    def is_active(self) -> bool:
        return True

    @property
    def is_staff(self) -> bool:
        return False

    @property
    def is_superuser(self) -> bool:
        return False


class TelegramAuthSession(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_AWAITING_CONTACT = 'awaiting_contact'
    STATUS_VERIFIED = 'verified'
    STATUS_CONSUMED = 'consumed'
    STATUS_EXPIRED = 'expired'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Ожидает перехода в бот'),
        (STATUS_AWAITING_CONTACT, 'Ожидает подтверждения контакта'),
        (STATUS_VERIFIED, 'Подтверждена'),
        (STATUS_CONSUMED, 'Использована'),
        (STATUS_EXPIRED, 'Истекла'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session_token = models.CharField('Токен сессии', max_length=64, unique=True, db_index=True)
    status = models.CharField(
        'Статус',
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
    )
    telegram_user_id = models.BigIntegerField('Telegram User ID', null=True, blank=True, db_index=True)
    telegram_username = models.CharField('Telegram @username', max_length=100, blank=True, default='')
    telegram_first_name = models.CharField('Telegram Имя', max_length=100, blank=True, default='')
    telegram_last_name = models.CharField('Telegram Фамилия', max_length=100, blank=True, default='')
    phone = models.CharField('Телефон', max_length=25, blank=True, default='')
    expires_at = models.DateTimeField('Истекает')
    created_at = models.DateTimeField('Создана', auto_now_add=True)
    verified_at = models.DateTimeField('Подтверждена', null=True, blank=True)
    callback_token = models.CharField(
        'Токен возврата из Telegram',
        max_length=64,
        blank=True,
        null=True,
        unique=True,
        db_index=True,
    )
    callback_consumed_at = models.DateTimeField(
        'Возврат из Telegram использован',
        null=True,
        blank=True,
    )

    class Meta:
        db_table = 'telegram_auth_sessions'
        ordering = ['-created_at']
        verbose_name = 'Сессия входа Telegram'
        verbose_name_plural = 'Сессии входа Telegram'

    def __str__(self) -> str:
        return f'{self.session_token[:12]}… ({self.status})'

    @property
    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at

    @classmethod
    def generate_token(cls) -> str:
        return secrets.token_urlsafe(32)[:48]

    @classmethod
    def create_session(cls, ttl_minutes: int = 10) -> 'TelegramAuthSession':
        return cls.objects.create(
            session_token=cls.generate_token(),
            status=cls.STATUS_PENDING,
            expires_at=timezone.now() + timedelta(minutes=ttl_minutes),
        )


class AdminTelegramLink(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='telegram_link',
        verbose_name='Администратор',
    )
    telegram_user_id = models.BigIntegerField(
        'Telegram User ID',
        unique=True,
        db_index=True,
        help_text='Узнайте свой ID, отправив боту команду /myid',
    )
    created_at = models.DateTimeField('Создана', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлена', auto_now=True)

    class Meta:
        db_table = 'admin_telegram_links'
        verbose_name = 'Telegram-привязка администратора'
        verbose_name_plural = 'Telegram-привязки администраторов'

    def __str__(self) -> str:
        return f'{self.user.username} ↔ TG:{self.telegram_user_id}'
