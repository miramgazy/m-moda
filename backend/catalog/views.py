import uuid

from django.conf import settings
from django.db.models import Count, Q
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import Category, DeliverySetting, Product, StoreSettings
from .serializers import (
    CategorySerializer,
    DeliverySettingSerializer,
    ProductSerializer,
    StoreSettingsSerializer,
)


def _pickup_address_payload() -> dict:
    return {
        'city': settings.PICKUP_DEFAULT_CITY,
        'postal_code': settings.PICKUP_DEFAULT_POSTAL_CODE,
        'address': settings.PICKUP_DEFAULT_ADDRESS,
    }


class CategoryListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        categories = (
            Category.objects.filter(is_active=True)
            .annotate(products_count=Count('products', filter=Q(products__is_active=True)))
            .order_by('sort_order', 'name')
        )
        return Response(CategorySerializer(categories, many=True).data)


class ProductListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        qs = (
            Product.objects.filter(is_active=True)
            .select_related('category')
            .prefetch_related('gallery_images')
            .order_by('sort_order', '-created_at')
        )

        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(article__icontains=search)
                | Q(description__icontains=search)
            )

        category_param = (request.query_params.get('category') or '').strip()
        if category_param:
            try:
                cat_uuid = uuid.UUID(category_param)
                qs = qs.filter(category_id=cat_uuid)
            except ValueError:
                qs = qs.filter(category__slug=category_param)

        in_stock_param = (request.query_params.get('in_stock') or '').strip().lower()
        if in_stock_param in ('true', '1', 'yes'):
            qs = qs.filter(stock_quantity__gt=0)
        elif in_stock_param in ('false', '0', 'no'):
            qs = qs.filter(stock_quantity__lte=0)

        color_param = (request.query_params.get('color') or '').strip()
        size_param = (request.query_params.get('size') or '').strip()

        if color_param:
            qs = qs.filter(colors__icontains=color_param)
        if size_param:
            qs = qs.filter(sizes__icontains=size_param)

        products = list(qs)

        # Exact case-insensitive token filtering for comma-separated colors/sizes
        if color_param:
            color_lower = color_param.lower()
            products = [
                p for p in products if any(c.lower() == color_lower for c in p.available_colors)
            ]
        if size_param:
            size_lower = size_param.lower()
            products = [
                p for p in products if any(s.lower() == size_lower for s in p.available_sizes)
            ]

        return Response(ProductSerializer(products, many=True).data)


class ProductDetailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, pk):
        product = (
            Product.objects.filter(pk=pk, is_active=True)
            .select_related('category')
            .prefetch_related('gallery_images')
            .first()
        )
        if product is None:
            return Response({'detail': 'Товар не найден.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(ProductSerializer(product).data)


class DeliverySettingsListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        tariffs = DeliverySetting.objects.filter(is_active=True).order_by(
            'delivery_type', 'min_quantity'
        )
        return Response(
            {
                'tariffs': DeliverySettingSerializer(tariffs, many=True).data,
                'pickup_address': _pickup_address_payload(),
            }
        )


class DeliveryCalculateView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        delivery_type = (
            request.query_params.get('delivery_type') or DeliverySetting.DELIVERY_MAIL
        ).strip()
        valid_types = {choice[0] for choice in DeliverySetting.DELIVERY_TYPE_CHOICES}
        if delivery_type not in valid_types:
            return Response(
                {'detail': f'Недопустимый способ доставки: {delivery_type}.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_qty = request.query_params.get('quantity', '1')
        try:
            quantity = int(raw_qty)
        except (TypeError, ValueError):
            return Response(
                {'detail': 'Параметр quantity должен быть целым числом.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if quantity < 0:
            return Response(
                {'detail': 'Количество не может быть отрицательным.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        cost = DeliverySetting.calculate_cost(delivery_type, quantity)
        return Response(
            {
                'delivery_type': delivery_type,
                'quantity': quantity,
                'cost': str(cost),
                'pickup_address': _pickup_address_payload(),
            }
        )


class PublicStoreSettingsView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        settings_obj = StoreSettings.get_solo()
        return Response(StoreSettingsSerializer(settings_obj).data)


class AdminStoreSettingsView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get(self, request):
        settings_obj = StoreSettings.get_solo()
        return Response(StoreSettingsSerializer(settings_obj).data)

    def put(self, request):
        settings_obj = StoreSettings.get_solo()
        serializer = StoreSettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(StoreSettingsSerializer(settings_obj).data, status=status.HTTP_200_OK)
