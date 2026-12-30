from django.contrib import admin
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline

from .models import Category, DeliverySetting, Product, ProductGalleryImage, StoreSettings


class StockStatusFilter(admin.SimpleListFilter):
    title = 'Наличие'
    parameter_name = 'stock_status'

    def lookups(self, request, model_admin):
        return [
            ('in_stock', 'В наличии'),
            ('out_of_stock', 'Нет в наличии'),
        ]

    def queryset(self, request, queryset):
        if self.value() == 'in_stock':
            return queryset.filter(stock_quantity__gt=0)
        if self.value() == 'out_of_stock':
            return queryset.filter(stock_quantity__lte=0)
        return queryset


@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    list_display = ('image_preview', 'name', 'slug', 'sort_order', 'is_active', 'updated_at')
    list_display_links = ('image_preview', 'name')
    list_filter = ('is_active',)
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}
    ordering = ('sort_order', 'name')

    @admin.display(description='Фото')
    def image_preview(self, obj: Category):
        url = obj.resolved_image_url
        if not url:
            return '—'
        return format_html(
            '<img src="{}" style="width:40px;height:40px;object-fit:cover;border-radius:6px;" />',
            url,
        )


class ProductGalleryImageInline(TabularInline):
    model = ProductGalleryImage
    extra = 1
    fields = ('image_preview', 'image', 'image_url', 'caption', 'sort_order')
    readonly_fields = ('image_preview',)

    @admin.display(description='Превью')
    def image_preview(self, obj: ProductGalleryImage):
        url = obj.resolved_image_url
        if not url:
            return '—'
        return format_html(
            '<img src="{}" style="width:48px;height:48px;object-fit:cover;border-radius:6px;" />',
            url,
        )


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    inlines = [ProductGalleryImageInline]
    list_display = (
        'image_preview',
        'article',
        'name',
        'category',
        'price_display',
        'stock_badge',
        'is_active',
        'sort_order',
    )
    list_display_links = ('image_preview', 'article', 'name')
    list_filter = ('is_active', 'category', StockStatusFilter)
    search_fields = ('article', 'name', 'description', 'colors', 'sizes')
    list_select_related = ('category',)
    ordering = ('sort_order', '-created_at')
    readonly_fields = ('created_at', 'updated_at', 'image_preview_large')
    fieldsets = (
        (
            'Основное',
            {
                'fields': (
                    'article',
                    'name',
                    'category',
                    'description',
                    'price',
                    'is_active',
                    'sort_order',
                )
            },
        ),
        (
            'Изображение',
            {
                'fields': ('image', 'image_url', 'image_preview_large'),
            },
        ),
        (
            'Варианты и остатки',
            {
                'fields': ('colors', 'sizes', 'stock_quantity', 'initial_quantity'),
            },
        ),
        (
            'Служебное',
            {
                'fields': ('created_at', 'updated_at'),
            },
        ),
    )

    @admin.display(description='Фото')
    def image_preview(self, obj: Product):
        url = obj.resolved_image_url
        if not url:
            return '—'
        return format_html(
            '<img src="{}" style="width:44px;height:44px;object-fit:cover;border-radius:6px;" />',
            url,
        )

    @admin.display(description='Предпросмотр')
    def image_preview_large(self, obj: Product):
        url = obj.resolved_image_url
        if not url:
            return 'Изображение не задано'
        return format_html(
            '<img src="{}" style="max-width:220px;max-height:220px;object-fit:cover;border-radius:10px;" />',
            url,
        )

    @admin.display(description='Цена')
    def price_display(self, obj: Product):
        return f'{obj.price:,.0f} ₸'.replace(',', ' ')

    @admin.display(description='Остаток')
    def stock_badge(self, obj: Product):
        if obj.stock_quantity > 0:
            return format_html(
                '<span style="color:#15803d;font-weight:600;">{} шт.</span>',
                obj.stock_quantity,
            )
        return format_html(
            '<span style="color:#b91c1c;font-weight:600;">Нет в наличии (0)</span>'
        )


@admin.register(DeliverySetting)
class DeliverySettingAdmin(ModelAdmin):
    list_display = ('delivery_type', 'min_quantity', 'max_quantity', 'cost', 'is_active', 'updated_at')
    list_filter = ('delivery_type', 'is_active')
    ordering = ('delivery_type', 'min_quantity')


@admin.register(StoreSettings)
class StoreSettingsAdmin(ModelAdmin):
    list_display = (
        'pickup_city',
        'pickup_address',
        'instagram_url',
        'tiktok_url',
        'whatsapp_phone',
        'updated_at',
    )
    readonly_fields = ('updated_at',)
    fieldsets = (
        (
            'Пункт самовывоза',
            {
                'fields': ('pickup_city', 'pickup_postal_code', 'pickup_address'),
                'description': (
                    'Этот адрес отображается клиентам на сайте, в оформлении заказа и '
                    'подставляется в новые заказы с типом доставки «Самовывоз».'
                ),
            },
        ),
        (
            'Социальные сети и мессенджеры',
            {
                'fields': ('instagram_url', 'tiktok_url', 'whatsapp_phone', 'updated_at'),
                'description': (
                    'Если поле заполнено — иконка автоматически отображается на сайте. '
                    'Если оставить пустым — иконка скрыта.'
                ),
            },
        ),
    )

    def changelist_view(self, request, extra_context=None):
        StoreSettings.get_solo()
        return super().changelist_view(request, extra_context=extra_context)

    def has_add_permission(self, request):
        return not StoreSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
