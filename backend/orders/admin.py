from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline

from .models import Order, OrderItem, PrintAgent


class OrderItemInline(TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = (
        'product',
        'product_article',
        'product_name',
        'selected_color',
        'selected_size',
        'product_price',
        'quantity',
        'total_price',
    )
    can_delete = False


@admin.register(Order)
class OrderAdmin(ModelAdmin):
    list_display = (
        'order_number',
        'customer_name',
        'customer_phone',
        'status_badge',
        'tracking_badge',
        'print_status_badge',
        'delivery_type',
        'total_amount_display',
        'created_at',
    )
    list_filter = ('status', 'is_printed', 'reprint_requested', 'delivery_type', 'created_at')
    search_fields = (
        'order_number',
        'tracking_number',
        'customer_name',
        'customer_phone',
        'delivery_city',
        'delivery_address',
    )
    readonly_fields = (
        'order_number',
        'customer',
        'items_total',
        'delivery_cost',
        'total_amount',
        'tracking_assigned_at',
        'tracking_assigned_by',
        'printed_at',
        'print_error',
        'created_at',
        'updated_at',
    )
    inlines = [OrderItemInline]
    ordering = ('-created_at',)
    actions = [
        'mark_confirmed',
        'mark_shipped',
        'mark_delivered',
        'mark_cancelled',
        'request_reprint',
    ]

    @admin.display(description='Статус')
    def status_badge(self, obj: Order):
        colors = {
            Order.STATUS_NEW: '#2563eb',
            Order.STATUS_CONFIRMED: '#7c3aed',
            Order.STATUS_SHIPPED: '#d97706',
            Order.STATUS_DELIVERED: '#15803d',
            Order.STATUS_CANCELLED: '#b91c1c',
        }
        color = colors.get(obj.status, '#374151')
        return format_html(
            '<span style="color:{};font-weight:600;">{}</span>',
            color,
            obj.get_status_display(),
        )

    @admin.display(description='Трек-номер')
    def tracking_badge(self, obj: Order):
        if not obj.tracking_number:
            return '—'
        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer" '
            'style="color:#0284c7;font-weight:600;font-family:monospace;">{}</a>',
            obj.tracking_url,
            obj.tracking_number,
        )

    @admin.display(description='Печать')
    def print_status_badge(self, obj: Order):
        if obj.print_error:
            return format_html('<span style="color:#b91c1c;font-weight:600;">Ошибка печати</span>')
        if obj.reprint_requested:
            return format_html('<span style="color:#d97706;font-weight:600;">Перепечать…</span>')
        if obj.is_printed:
            return format_html('<span style="color:#15803d;font-weight:600;">Распечатан</span>')
        return format_html('<span style="color:#6b7280;">Ожидает печати</span>')

    @admin.display(description='Итого')
    def total_amount_display(self, obj: Order):
        return f'{obj.total_amount:,.0f} ₸'.replace(',', ' ')

    @admin.action(description='Отметить как «Подтверждён»')
    def mark_confirmed(self, request, queryset):
        queryset.update(status=Order.STATUS_CONFIRMED)

    @admin.action(description='Отметить как «Отправлен»')
    def mark_shipped(self, request, queryset):
        queryset.update(status=Order.STATUS_SHIPPED)

    @admin.action(description='Отметить как «Доставлен»')
    def mark_delivered(self, request, queryset):
        queryset.update(status=Order.STATUS_DELIVERED)

    @admin.action(description='Отметить как «Отменён»')
    def mark_cancelled(self, request, queryset):
        queryset.update(status=Order.STATUS_CANCELLED)

    @admin.action(description='Отправить на повторную печать накладной')
    def request_reprint(self, request, queryset):
        queryset.update(reprint_requested=True, print_error='')


@admin.register(PrintAgent)
class PrintAgentAdmin(ModelAdmin):
    list_display = (
        'online_badge',
        'name',
        'hostname',
        'mode_badge',
        'printer_name',
        'auto_print_enabled',
        'printed_count',
        'heartbeat_ago',
        'last_error_short',
    )
    list_filter = ('status', 'print_mode', 'printer_type', 'auto_print_enabled')
    search_fields = ('name', 'agent_id', 'hostname', 'printer_name')
    readonly_fields = (
        'agent_id',
        'hostname',
        'app_version',
        'status',
        'printer_type',
        'print_mode',
        'label_size',
        'printer_name',
        'auto_print_enabled',
        'qr_enabled',
        'last_heartbeat_at',
        'last_printed_at',
        'printed_count',
        'last_error',
        'created_at',
        'updated_at',
    )
    ordering = ('-last_heartbeat_at', 'name')

    @admin.display(description='Состояние')
    def online_badge(self, obj: PrintAgent):
        eff = obj.effective_status
        if eff == PrintAgent.STATUS_ONLINE:
            return format_html(
                '<span style="color:#15803d;font-weight:700;">● Онлайн</span>'
            )
        if eff == PrintAgent.STATUS_ERROR:
            return format_html(
                '<span style="color:#d97706;font-weight:700;">● Онлайн (ошибка)</span>'
            )
        return format_html(
            '<span style="color:#b91c1c;font-weight:700;">● Оффлайн</span>'
        )

    @admin.display(description='Формат')
    def mode_badge(self, obj: PrintAgent):
        if obj.print_mode == PrintAgent.MODE_LABEL:
            size = f' ({obj.label_size})' if obj.label_size else ''
            return f'Этикетка{size}'
        return 'Чековый'

    @admin.display(description='Последний сигнал')
    def heartbeat_ago(self, obj: PrintAgent):
        if not obj.last_heartbeat_at:
            return 'Никогда'
        seconds = max(0, int((timezone.now() - obj.last_heartbeat_at).total_seconds()))
        if seconds < 60:
            return f'{seconds} сек. назад'
        minutes = seconds // 60
        if minutes < 60:
            return f'{minutes} мин. назад'
        hours = minutes // 60
        if hours < 24:
            return f'{hours} ч. назад'
        return f'{hours // 24} дн. назад'

    @admin.display(description='Ошибка')
    def last_error_short(self, obj: PrintAgent):
        if not obj.last_error:
            return '—'
        return obj.last_error[:60] + ('…' if len(obj.last_error) > 60 else '')
