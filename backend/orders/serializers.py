from rest_framework import serializers

from catalog.models import DeliverySetting

from .models import Order, OrderItem, PrintAgent


class OrderItemInputSerializer(serializers.Serializer):
    product_id = serializers.UUIDField(required=True)
    quantity = serializers.IntegerField(min_value=1, required=True)
    selected_color = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    selected_size = serializers.CharField(max_length=50, required=False, allow_blank=True, default='')


class OrderCustomerInputSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    last_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')


class OrderDeliveryInputSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=DeliverySetting.DELIVERY_TYPE_CHOICES, required=True)
    city = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    postal_code = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')
    address = serializers.CharField(required=False, allow_blank=True, default='')


class CreateOrderSerializer(serializers.Serializer):
    items = OrderItemInputSerializer(many=True, allow_empty=False)
    customer = OrderCustomerInputSerializer(required=False, default=dict)
    delivery = OrderDeliveryInputSerializer(required=True)
    save_address_to_profile = serializers.BooleanField(required=False, default=False)


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = [
            'id',
            'product',
            'product_article',
            'product_name',
            'product_price',
            'quantity',
            'selected_color',
            'selected_size',
            'total_price',
        ]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    tracking_url = serializers.ReadOnlyField()

    class Meta:
        model = Order
        fields = [
            'id',
            'order_number',
            'customer_name',
            'customer_phone',
            'status',
            'status_display',
            'delivery_type',
            'delivery_cost',
            'delivery_city',
            'delivery_postal_code',
            'delivery_address',
            'items_total',
            'total_amount',
            'tracking_number',
            'tracking_url',
            'tracking_assigned_at',
            'is_printed',
            'printed_at',
            'reprint_requested',
            'items',
            'created_at',
            'updated_at',
        ]


class PrintAgentSerializer(serializers.ModelSerializer):
    is_online = serializers.ReadOnlyField()
    effective_status = serializers.ReadOnlyField()
    printer_type_display = serializers.CharField(source='get_printer_type_display', read_only=True)
    print_mode_display = serializers.CharField(source='get_print_mode_display', read_only=True)

    class Meta:
        model = PrintAgent
        fields = [
            'id',
            'agent_id',
            'name',
            'hostname',
            'app_version',
            'status',
            'effective_status',
            'is_online',
            'printer_type',
            'printer_type_display',
            'print_mode',
            'print_mode_display',
            'label_size',
            'printer_name',
            'auto_print_enabled',
            'qr_enabled',
            'last_heartbeat_at',
            'last_printed_at',
            'printed_count',
            'last_error',
            'updated_at',
        ]
