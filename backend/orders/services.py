from collections import defaultdict
from decimal import Decimal
import secrets

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from accounts.models import CustomerProfile
from catalog.models import DeliverySetting, Product
from telegram_bot.notifications import send_order_notifications

from .models import Order, OrderItem


def generate_order_number() -> str:
    date_part = timezone.localdate().strftime('%Y%m%d')
    for _ in range(10):
        suffix = secrets.token_hex(2).upper()
        candidate = f'MM-{date_part}-{suffix}'
        if not Order.objects.filter(order_number=candidate).exists():
            return candidate
    return f'MM-{date_part}-{secrets.token_hex(4).upper()}'


def create_order_atomic(
    customer_profile: CustomerProfile,
    validated_data: dict,
) -> Order:
    items_data = validated_data['items']
    customer_input = validated_data.get('customer') or {}
    delivery_input = validated_data['delivery']
    save_address = validated_data.get('save_address_to_profile', False)

    first_name = (customer_input.get('first_name') or customer_profile.first_name or '').strip()
    last_name = (customer_input.get('last_name') or customer_profile.last_name or '').strip()
    customer_name = f'{first_name} {last_name}'.strip()
    if not customer_name:
        raise ValidationError({'customer': 'Укажите имя и фамилию получателя.'})

    delivery_type = delivery_input['type']
    delivery_city = (delivery_input.get('city') or '').strip()
    delivery_postal_code = (delivery_input.get('postal_code') or '').strip()
    delivery_address = (delivery_input.get('address') or '').strip()

    if delivery_type == DeliverySetting.DELIVERY_PICKUP:
        delivery_city = delivery_city or settings.PICKUP_DEFAULT_CITY
        delivery_postal_code = delivery_postal_code or settings.PICKUP_DEFAULT_POSTAL_CODE
        delivery_address = delivery_address or settings.PICKUP_DEFAULT_ADDRESS
    else:
        errors = {}
        if not delivery_city:
            errors['delivery_city'] = 'Укажите город доставки.'
        if not delivery_address:
            errors['delivery_address'] = 'Укажите адрес доставки.'
        if errors:
            raise ValidationError(errors)

    # Aggregate total quantity per product_id in case multiple variants of the same product are ordered
    requested_by_product: dict = defaultdict(int)
    for item in items_data:
        requested_by_product[item['product_id']] += item['quantity']

    product_ids = sorted(requested_by_product.keys())

    with transaction.atomic():
        locked_products = list(
            Product.objects.select_for_update()
            .filter(id__in=product_ids)
            .order_by('id')
        )
        products_map = {p.id: p for p in locked_products}

        for pid, req_qty in requested_by_product.items():
            product = products_map.get(pid)
            if product is None or not product.is_active:
                raise ValidationError(
                    {'items': f'Товар с ID {pid} недоступен для заказа.'}
                )
            if product.stock_quantity < req_qty:
                raise ValidationError(
                    {
                        'items': (
                            f'Недостаточно товара «{product.name}» на складе '
                            f'(доступно: {max(product.stock_quantity, 0)} шт., запрошено: {req_qty} шт.).'
                        )
                    }
                )

        items_total = Decimal('0.00')
        total_quantity = 0
        order_items_to_create = []

        for item in items_data:
            product = products_map[item['product_id']]
            qty = item['quantity']
            line_total = product.price * qty
            items_total += line_total
            total_quantity += qty
            order_items_to_create.append(
                OrderItem(
                    product=product,
                    product_article=product.article,
                    product_name=product.name,
                    product_price=product.price,
                    quantity=qty,
                    selected_color=(item.get('selected_color') or '').strip(),
                    selected_size=(item.get('selected_size') or '').strip(),
                    total_price=line_total,
                )
            )

        # Atomically deduct stock
        for pid, req_qty in requested_by_product.items():
            product = products_map[pid]
            product.stock_quantity -= req_qty
            product.save(update_fields=['stock_quantity', 'updated_at'])

        delivery_cost = DeliverySetting.calculate_cost(delivery_type, total_quantity)
        total_amount = items_total + delivery_cost

        order = Order.objects.create(
            order_number=generate_order_number(),
            customer=customer_profile,
            customer_name=customer_name,
            customer_phone=customer_profile.phone,
            status=Order.STATUS_NEW,
            delivery_type=delivery_type,
            delivery_cost=delivery_cost,
            delivery_city=delivery_city,
            delivery_postal_code=delivery_postal_code,
            delivery_address=delivery_address,
            items_total=items_total,
            total_amount=total_amount,
        )

        for oi in order_items_to_create:
            oi.order = order
        OrderItem.objects.bulk_create(order_items_to_create)

        if save_address:
            if first_name:
                customer_profile.first_name = first_name
            if last_name:
                customer_profile.last_name = last_name
            customer_profile.delivery_type = delivery_type
            customer_profile.delivery_city = delivery_city
            customer_profile.delivery_postal_code = delivery_postal_code
            customer_profile.delivery_address = delivery_address
            customer_profile.save(
                update_fields=[
                    'first_name',
                    'last_name',
                    'delivery_type',
                    'delivery_city',
                    'delivery_postal_code',
                    'delivery_address',
                    'updated_at',
                ]
            )

    # Re-fetch with items for notifications and API response
    order = Order.objects.select_related('customer').prefetch_related('items').get(pk=order.pk)

    # Send Telegram notifications AFTER commit; failures never roll back the order
    send_order_notifications(order)

    return order
