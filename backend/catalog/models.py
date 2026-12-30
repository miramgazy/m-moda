from decimal import Decimal
import re
import uuid

from django.conf import settings
from django.db import models


class Category(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField('Название', max_length=100, unique=True)
    slug = models.SlugField('Slug', max_length=100, unique=True)
    description = models.TextField('Описание', blank=True, default='')
    image = models.ImageField(
        'Изображение (файл)',
        upload_to='categories/',
        blank=True,
        null=True,
    )
    image_url = models.TextField(
        'URL изображения',
        blank=True,
        default='',
        help_text='Опционально: внешний URL или data URI, если не загружен файл',
    )
    sort_order = models.IntegerField('Порядок сортировки', default=0)
    is_active = models.BooleanField('Активна', default=True, db_index=True)
    created_at = models.DateTimeField('Создана', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлена', auto_now=True)

    class Meta:
        db_table = 'categories'
        ordering = ['sort_order', 'name']
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'

    def __str__(self) -> str:
        return self.name

    @property
    def resolved_image_url(self) -> str:
        if self.image:
            try:
                return self.image.url
            except ValueError:
                pass
        return self.image_url or ''


class Product(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    article = models.CharField('Артикул', max_length=100, unique=True, db_index=True)
    name = models.CharField('Название', max_length=255, db_index=True)
    description = models.TextField('Описание', blank=True, default='')
    image = models.ImageField(
        'Фотография (файл)',
        upload_to='products/',
        blank=True,
        null=True,
    )
    image_url = models.TextField(
        'URL фотографии',
        blank=True,
        default='',
        help_text='Опционально: внешний URL или data:image/...;base64,...',
    )
    colors = models.TextField(
        'Цвета',
        blank=True,
        default='',
        help_text='Через запятую, например: Чёрный, Белый, Бежевый',
    )
    sizes = models.TextField(
        'Размеры',
        blank=True,
        default='',
        help_text='Через запятую, например: S, M, L, XL',
    )
    price = models.DecimalField('Цена (₸)', max_digits=10, decimal_places=2)
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='products',
        verbose_name='Категория',
    )
    stock_quantity = models.IntegerField('Остаток на складе', default=0)
    initial_quantity = models.IntegerField('Начальное количество', default=0)
    is_active = models.BooleanField('Активен', default=True, db_index=True)
    sort_order = models.IntegerField('Порядок сортировки', default=0)
    created_at = models.DateTimeField('Создан', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлён', auto_now=True)

    class Meta:
        db_table = 'products'
        ordering = ['sort_order', '-created_at']
        verbose_name = 'Товар'
        verbose_name_plural = 'Товары'

    def __str__(self) -> str:
        return f'{self.article} — {self.name}'

    @property
    def resolved_image_url(self) -> str:
        if self.image:
            try:
                return self.image.url
            except ValueError:
                pass
        return self.image_url or ''

    @property
    def available_colors(self) -> list[str]:
        return [c.strip() for c in self.colors.split(',') if c.strip()]

    @property
    def available_sizes(self) -> list[str]:
        return [s.strip() for s in self.sizes.split(',') if s.strip()]

    @property
    def in_stock(self) -> bool:
        return self.stock_quantity > 0


class ProductGalleryImage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='gallery_images',
        verbose_name='Товар',
    )
    image = models.ImageField(
        'Изображение (файл)',
        upload_to='products/gallery/',
        blank=True,
        null=True,
    )
    image_url = models.TextField(
        'URL изображения',
        blank=True,
        default='',
        help_text='Опционально: внешний URL, если не загружен файл',
    )
    caption = models.CharField('Подпись', max_length=255, blank=True, default='')
    sort_order = models.IntegerField('Порядок', default=0)
    created_at = models.DateTimeField('Создано', auto_now_add=True)

    class Meta:
        db_table = 'product_gallery_images'
        ordering = ['sort_order', 'created_at']
        verbose_name = 'Фото галереи товара'
        verbose_name_plural = 'Галерея товара'

    def __str__(self) -> str:
        return self.caption or f'Фото #{self.sort_order} ({self.product.article})'

    @property
    def resolved_image_url(self) -> str:
        if self.image:
            try:
                return self.image.url
            except ValueError:
                pass
        return self.image_url or ''


class DeliverySetting(models.Model):
    DELIVERY_PICKUP = 'pickup'
    DELIVERY_MAIL = 'mail'
    DELIVERY_TYPE_CHOICES = [
        (DELIVERY_PICKUP, 'Самовывоз'),
        (DELIVERY_MAIL, 'Доставка'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    delivery_type = models.CharField(
        'Способ доставки',
        max_length=50,
        choices=DELIVERY_TYPE_CHOICES,
        db_index=True,
    )
    min_quantity = models.IntegerField('Мин. количество')
    max_quantity = models.IntegerField('Макс. количество')
    cost = models.DecimalField('Стоимость (₸)', max_digits=10, decimal_places=2)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField('Создан', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлён', auto_now=True)

    class Meta:
        db_table = 'delivery_settings'
        ordering = ['delivery_type', 'min_quantity']
        verbose_name = 'Тариф доставки'
        verbose_name_plural = 'Тарифы доставки'

    def __str__(self) -> str:
        return (
            f'{self.get_delivery_type_display()}: '
            f'{self.min_quantity}–{self.max_quantity} шт. = {self.cost} ₸'
        )

    @classmethod
    def calculate_cost(cls, delivery_type: str, quantity: int) -> Decimal:
        if quantity <= 0:
            return Decimal('0.00')

        qs = cls.objects.filter(delivery_type=delivery_type, is_active=True)
        exact = (
            qs.filter(min_quantity__lte=quantity, max_quantity__gte=quantity)
            .order_by('-min_quantity')
            .first()
        )
        if exact is not None:
            return exact.cost

        fallback = (
            qs.filter(min_quantity__lte=quantity)
            .order_by('-min_quantity')
            .first()
        )
        if fallback is not None:
            return fallback.cost

        return Decimal('0.00')


class StoreSettings(models.Model):
    pickup_city = models.CharField(
        'Город самовывоза',
        max_length=100,
        blank=True,
        default='Алматы',
        help_text='Город, в котором находится пункт самовывоза (например: Алматы).',
    )
    pickup_postal_code = models.CharField(
        'Почтовый индекс',
        max_length=20,
        blank=True,
        default='050000',
        help_text='Опционально: почтовый индекс пункта самовывоза.',
    )
    pickup_address = models.CharField(
        'Адрес заведения (самовывоз)',
        max_length=255,
        blank=True,
        default='ул. Пушкина 2, магазин Medina_style',
        help_text='Улица, дом, название магазина/офиса, откуда клиенты забирают заказы.',
    )
    instagram_url = models.CharField(
        'Instagram',
        max_length=255,
        blank=True,
        default='',
        help_text='Ссылка (https://instagram.com/...) или @username. Пусто — иконка скрыта.',
    )
    tiktok_url = models.CharField(
        'TikTok',
        max_length=255,
        blank=True,
        default='',
        help_text='Ссылка (https://tiktok.com/@...) или @username. Пусто — иконка скрыта.',
    )
    whatsapp_phone = models.CharField(
        'WhatsApp номер или ссылка',
        max_length=100,
        blank=True,
        default='',
        help_text='Номер (например +7 701 555 44 33) или ссылка https://wa.me/... Пусто — иконка скрыта.',
    )
    updated_at = models.DateTimeField('Обновлено', auto_now=True)

    class Meta:
        db_table = 'store_settings'
        verbose_name = 'Настройки магазина (самовывоз и соцсети)'
        verbose_name_plural = 'Настройки магазина (самовывоз и соцсети)'

    def __str__(self) -> str:
        return 'Настройки магазина MEDINA MODA'

    def save(self, *args, **kwargs):
        self.pk = 1
        self.pickup_city = (self.pickup_city or '').strip() or settings.PICKUP_DEFAULT_CITY
        self.pickup_postal_code = (self.pickup_postal_code or '').strip()
        self.pickup_address = (self.pickup_address or '').strip() or settings.PICKUP_DEFAULT_ADDRESS
        self.instagram_url = self._normalize_social_url(self.instagram_url, 'https://instagram.com/')
        self.tiktok_url = self._normalize_social_url(self.tiktok_url, 'https://www.tiktok.com/@')
        self.whatsapp_phone = (self.whatsapp_phone or '').strip()
        super().save(*args, **kwargs)

    @staticmethod
    def _normalize_social_url(raw: str, base_prefix: str) -> str:
        val = (raw or '').strip()
        if not val:
            return ''
        if val.startswith('http://') or val.startswith('https://'):
            return val
        if '.' in val and '/' in val:
            return f'https://{val}'
        username = val.lstrip('@').strip()
        if not username:
            return ''
        return f'{base_prefix}{username}'

    @property
    def resolved_whatsapp_url(self) -> str:
        val = (self.whatsapp_phone or '').strip()
        if not val:
            return ''
        if val.startswith('http://') or val.startswith('https://'):
            return val
        digits = re.sub(r'\D', '', val)
        if not digits:
            return ''
        if len(digits) == 11 and digits.startswith('8'):
            digits = '7' + digits[1:]
        return f'https://wa.me/{digits}'

    @classmethod
    def get_solo(cls) -> 'StoreSettings':
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @classmethod
    def get_pickup_address(cls) -> dict:
        obj = cls.get_solo()
        return {
            'city': (obj.pickup_city or '').strip() or settings.PICKUP_DEFAULT_CITY,
            'postal_code': (obj.pickup_postal_code or '').strip(),
            'address': (obj.pickup_address or '').strip() or settings.PICKUP_DEFAULT_ADDRESS,
        }
