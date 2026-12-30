import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from accounts.models import CustomerProfile
from catalog.models import Product


class Order(models.Model):
    STATUS_NEW = 'new'
    STATUS_CONFIRMED = 'confirmed'
    STATUS_SHIPPED = 'shipped'
    STATUS_DELIVERED = 'delivered'
    STATUS_CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (STATUS_NEW, 'Новый'),
        (STATUS_CONFIRMED, 'Подтверждён'),
        (STATUS_SHIPPED, 'Отправлен'),
        (STATUS_DELIVERED, 'Доставлен'),
        (STATUS_CANCELLED, 'Отменён'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order_number = models.CharField('Номер заказа', max_length=50, unique=True, db_index=True)
    customer = models.ForeignKey(
        CustomerProfile,
        on_delete=models.SET_NULL,
        null=True,
        related_name='orders',
        verbose_name='Клиент',
    )
    customer_name = models.CharField('ФИО клиента', max_length=255)
    customer_phone = models.CharField('Телефон клиента', max_length=50, db_index=True)
    status = models.CharField(
        'Статус',
        max_length=30,
        choices=STATUS_CHOICES,
        default=STATUS_NEW,
        db_index=True,
    )
    delivery_type = models.CharField('Способ доставки', max_length=50)
    delivery_cost = models.DecimalField('Стоимость доставки (₸)', max_digits=10, decimal_places=2, default=0)
    delivery_city = models.CharField('Город', max_length=100, blank=True, default='')
    delivery_postal_code = models.CharField('Индекс', max_length=20, blank=True, default='')
    delivery_address = models.TextField('Адрес доставки', blank=True, default='')
    items_total = models.DecimalField('Сумма товаров (₸)', max_digits=10, decimal_places=2, default=0)
    total_amount = models.DecimalField('Итого к оплате (₸)', max_digits=10, decimal_places=2, default=0)
    # Tracking number (Kazpost / post.kz)
    tracking_number = models.CharField(
        'Трек-номер',
        max_length=100,
        blank=True,
        default='',
        db_index=True,
    )
    tracking_assigned_at = models.DateTimeField('Трек присвоен', null=True, blank=True)
    tracking_assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tracked_orders',
        verbose_name='Трек присвоил',
    )
    # Print agent tracking (separate from business order status)
    is_printed = models.BooleanField('Распечатан', default=False, db_index=True)
    printed_at = models.DateTimeField('Время печати', null=True, blank=True)
    reprint_requested = models.BooleanField('Запрошена перепечать', default=False, db_index=True)
    print_error = models.TextField('Ошибка печати', blank=True, default='')
    created_at = models.DateTimeField('Создан', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлён', auto_now=True)

    class Meta:
        db_table = 'orders'
        ordering = ['-created_at']
        verbose_name = 'Заказ'
        verbose_name_plural = 'Заказы'

    def __str__(self) -> str:
        return f'{self.order_number} — {self.customer_name} ({self.total_amount} ₸)'

    @property
    def tracking_url(self) -> str:
        code = (self.tracking_number or '').strip()
        if not code:
            return ''
        return f'https://post.kz/services/postal/{code}'


class OrderItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='Заказ',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name='Товар',
    )
    product_article = models.CharField('Артикул', max_length=100)
    product_name = models.CharField('Название товара', max_length=255)
    product_price = models.DecimalField('Цена (₸)', max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField('Количество', default=1)
    selected_color = models.CharField('Цвет', max_length=100, blank=True, default='')
    selected_size = models.CharField('Размер', max_length=50, blank=True, default='')
    total_price = models.DecimalField('Сумма (₸)', max_digits=10, decimal_places=2)

    class Meta:
        db_table = 'order_items'
        verbose_name = 'Позиция заказа'
        verbose_name_plural = 'Позиции заказов'

    def __str__(self) -> str:
        return f'{self.product_name} × {self.quantity}'


class PrintAgent(models.Model):
    ONLINE_THRESHOLD_SECONDS = 45

    STATUS_ONLINE = 'online'
    STATUS_OFFLINE = 'offline'
    STATUS_ERROR = 'error'
    STATUS_CHOICES = [
        (STATUS_ONLINE, 'Онлайн'),
        (STATUS_OFFLINE, 'Оффлайн'),
        (STATUS_ERROR, 'Ошибка'),
    ]

    PRINTER_WINDOWS = 'windows'
    PRINTER_NETWORK = 'network'
    PRINTER_TYPE_CHOICES = [
        (PRINTER_WINDOWS, 'Windows-принтер'),
        (PRINTER_NETWORK, 'Сетевой IP:9100'),
    ]

    MODE_RECEIPT = 'receipt'
    MODE_LABEL = 'label'
    PRINT_MODE_CHOICES = [
        (MODE_RECEIPT, 'Чековый принтер'),
        (MODE_LABEL, 'Принтер этикеток'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent_id = models.CharField('ID агента', max_length=100, unique=True, db_index=True)
    name = models.CharField('Название агента', max_length=150, default='Агент печати')
    hostname = models.CharField('Компьютер', max_length=150, blank=True, default='')
    app_version = models.CharField('Версия', max_length=50, blank=True, default='')
    status = models.CharField(
        'Статус',
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_OFFLINE,
    )
    printer_type = models.CharField(
        'Тип подключения',
        max_length=20,
        choices=PRINTER_TYPE_CHOICES,
        default=PRINTER_WINDOWS,
    )
    print_mode = models.CharField(
        'Режим печати',
        max_length=20,
        choices=PRINT_MODE_CHOICES,
        default=MODE_RECEIPT,
    )
    label_size = models.CharField(
        'Размер этикетки',
        max_length=50,
        blank=True,
        default='',
        help_text='Например: 75×120 мм или 100×150 мм',
    )
    printer_name = models.CharField('Принтер', max_length=255, blank=True, default='')
    auto_print_enabled = models.BooleanField('Автопечать', default=False)
    qr_enabled = models.BooleanField('QR-код', default=True)
    last_heartbeat_at = models.DateTimeField('Последний сигнал', null=True, blank=True, db_index=True)
    last_printed_at = models.DateTimeField('Последняя печать', null=True, blank=True)
    printed_count = models.PositiveIntegerField('Распечатано заказов', default=0)
    last_error = models.TextField('Последняя ошибка', blank=True, default='')
    created_at = models.DateTimeField('Создан', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлён', auto_now=True)

    class Meta:
        db_table = 'print_agents'
        ordering = ['-last_heartbeat_at', 'name']
        verbose_name = 'Агент печати'
        verbose_name_plural = 'Агенты печати'

    def __str__(self) -> str:
        state = 'Онлайн' if self.is_online else 'Оффлайн'
        return f'{self.name} ({state})'

    @property
    def is_online(self) -> bool:
        if self.status == self.STATUS_OFFLINE or self.last_heartbeat_at is None:
            return False
        delta = (timezone.now() - self.last_heartbeat_at).total_seconds()
        return delta <= self.ONLINE_THRESHOLD_SECONDS

    @property
    def effective_status(self) -> str:
        if not self.is_online:
            return self.STATUS_OFFLINE
        if self.status == self.STATUS_ERROR or bool(self.last_error.strip()):
            return self.STATUS_ERROR
        return self.STATUS_ONLINE
