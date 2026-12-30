from rest_framework import serializers

from .models import Category, DeliverySetting, Product, ProductGalleryImage, StoreSettings


class ProductGalleryImageSerializer(serializers.ModelSerializer):
    resolved_image_url = serializers.ReadOnlyField()

    class Meta:
        model = ProductGalleryImage
        fields = [
            'id',
            'resolved_image_url',
            'caption',
            'sort_order',
        ]


class CategorySerializer(serializers.ModelSerializer):
    resolved_image_url = serializers.ReadOnlyField()
    products_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = [
            'id',
            'name',
            'slug',
            'description',
            'resolved_image_url',
            'sort_order',
            'products_count',
        ]


class ProductSerializer(serializers.ModelSerializer):
    resolved_image_url = serializers.ReadOnlyField()
    available_colors = serializers.ReadOnlyField()
    available_sizes = serializers.ReadOnlyField()
    in_stock = serializers.ReadOnlyField()
    category_name = serializers.CharField(source='category.name', read_only=True, default='')
    category_slug = serializers.CharField(source='category.slug', read_only=True, default='')
    gallery_images = ProductGalleryImageSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            'id',
            'article',
            'name',
            'description',
            'resolved_image_url',
            'gallery_images',
            'colors',
            'sizes',
            'available_colors',
            'available_sizes',
            'price',
            'category',
            'category_name',
            'category_slug',
            'stock_quantity',
            'initial_quantity',
            'in_stock',
            'is_active',
            'sort_order',
            'created_at',
            'updated_at',
        ]


class DeliverySettingSerializer(serializers.ModelSerializer):
    delivery_type_display = serializers.CharField(source='get_delivery_type_display', read_only=True)

    class Meta:
        model = DeliverySetting
        fields = [
            'id',
            'delivery_type',
            'delivery_type_display',
            'min_quantity',
            'max_quantity',
            'cost',
            'is_active',
        ]


class StoreSettingsSerializer(serializers.ModelSerializer):
    whatsapp_url = serializers.ReadOnlyField(source='resolved_whatsapp_url')

    class Meta:
        model = StoreSettings
        fields = [
            'pickup_city',
            'pickup_postal_code',
            'pickup_address',
            'instagram_url',
            'tiktok_url',
            'whatsapp_phone',
            'whatsapp_url',
            'updated_at',
        ]
        read_only_fields = ['whatsapp_url', 'updated_at']

    def validate_pickup_city(self, value: str) -> str:
        cleaned = (value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('Укажите город самовывоза.')
        return cleaned

    def validate_pickup_address(self, value: str) -> str:
        cleaned = (value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('Укажите адрес заведения для самовывоза.')
        return cleaned
