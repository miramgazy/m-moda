from django.conf import settings
from rest_framework import serializers

from .models import AdminTelegramLink, CustomerProfile


class CustomerProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()
    is_admin = serializers.SerializerMethodField()

    class Meta:
        model = CustomerProfile
        fields = [
            'id',
            'telegram_user_id',
            'telegram_username',
            'phone',
            'first_name',
            'last_name',
            'full_name',
            'delivery_type',
            'delivery_city',
            'delivery_postal_code',
            'delivery_address',
            'onboarding_completed',
            'is_admin',
            'created_at',
            'updated_at',
            'last_login_at',
        ]
        read_only_fields = [
            'id',
            'telegram_user_id',
            'telegram_username',
            'phone',
            'onboarding_completed',
            'is_admin',
            'created_at',
            'updated_at',
            'last_login_at',
        ]

    def get_is_admin(self, obj: CustomerProfile) -> bool:
        if not obj.telegram_user_id:
            return False
        return AdminTelegramLink.objects.filter(
            telegram_user_id=obj.telegram_user_id,
            user__is_active=True,
            user__is_staff=True,
        ).exists()


class ProfileUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=100, required=True, allow_blank=False)
    last_name = serializers.CharField(max_length=100, required=True, allow_blank=False)
    delivery_type = serializers.ChoiceField(
        choices=CustomerProfile.DELIVERY_TYPE_CHOICES,
        default=CustomerProfile.DELIVERY_MAIL,
    )
    delivery_city = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    delivery_postal_code = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')
    delivery_address = serializers.CharField(required=False, allow_blank=True, default='')

    def validate_first_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Укажите имя.')
        return cleaned

    def validate_last_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Укажите фамилию.')
        return cleaned

    def validate(self, attrs):
        delivery_type = attrs.get('delivery_type', CustomerProfile.DELIVERY_MAIL)
        city = attrs.get('delivery_city', '').strip()
        postal_code = attrs.get('delivery_postal_code', '').strip()
        address = attrs.get('delivery_address', '').strip()

        if delivery_type == CustomerProfile.DELIVERY_PICKUP:
            attrs['delivery_city'] = city or settings.PICKUP_DEFAULT_CITY
            attrs['delivery_postal_code'] = postal_code or settings.PICKUP_DEFAULT_POSTAL_CODE
            attrs['delivery_address'] = address or settings.PICKUP_DEFAULT_ADDRESS
        else:
            errors = {}
            if not city:
                errors['delivery_city'] = 'Укажите город доставки.'
            if not address:
                errors['delivery_address'] = 'Укажите адрес доставки.'
            if errors:
                raise serializers.ValidationError(errors)
            attrs['delivery_city'] = city
            attrs['delivery_postal_code'] = postal_code
            attrs['delivery_address'] = address

        return attrs


class TelegramExchangeSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=64, required=True, allow_blank=False)
