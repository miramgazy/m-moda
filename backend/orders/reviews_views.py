from django.db.models import Avg, Count
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from accounts.authentication import CustomerJWTAuthentication
from accounts.models import CustomerProfile
from accounts.permissions import IsAuthenticatedCustomer
from catalog.models import Product

from .models import CustomerReview, Order

ELIGIBLE_REVIEW_STATUSES = (Order.STATUS_SHIPPED, Order.STATUS_DELIVERED)


def _format_public_author_name(full_name: str) -> str:
    cleaned = (full_name or '').strip()
    if not cleaned:
        return 'Клиент MEDINA MODA'
    parts = cleaned.split()
    if len(parts) >= 2:
        return f'{parts[0]} {parts[1][0].upper()}.'
    return parts[0]


def _serialize_public_review(review: CustomerReview) -> dict:
    product_name = review.product_name_snapshot
    if not product_name and review.product:
        product_name = review.product.name
    return {
        'id': str(review.id),
        'author_name': review.author_name,
        'author_city': review.author_city,
        'rating': review.rating,
        'comment': review.comment,
        'product_id': str(review.product_id) if review.product_id else None,
        'product_name': product_name,
        'is_verified_purchase': review.order_id is not None,
        'admin_reply': review.admin_reply,
        'admin_replied_at': review.admin_replied_at.isoformat() if review.admin_replied_at else None,
        'created_at': review.created_at.isoformat(),
    }


def _serialize_admin_review(review: CustomerReview) -> dict:
    data = _serialize_public_review(review)
    data.update(
        {
            'moderation_status': review.moderation_status,
            'moderation_status_display': review.get_moderation_status_display(),
            'order_number': review.order.order_number if review.order else '',
            'customer_phone': review.order.customer_phone if review.order else (review.customer.phone if review.customer else ''),
            'moderated_by': review.moderated_by.username if review.moderated_by else '',
            'moderated_at': review.moderated_at.isoformat() if review.moderated_at else None,
        }
    )
    return data


def _build_public_summary(qs) -> dict:
    agg = qs.aggregate(avg=Avg('rating'), total=Count('id'))
    total = int(agg['total'] or 0)
    avg_val = round(float(agg['avg']), 1) if agg['avg'] is not None else 0.0

    distribution = {str(star): 0 for star in range(5, 0, -1)}
    for row in qs.values('rating').annotate(cnt=Count('id')):
        key = str(row['rating'])
        if key in distribution:
            distribution[key] = int(row['cnt'])

    return {
        'average_rating': avg_val,
        'total_count': total,
        'distribution': distribution,
    }


def _serialize_order_for_review(order: Order) -> dict:
    items = []
    seen_products = set()
    for item in order.items.select_related('product').all():
        pid = str(item.product_id) if item.product_id else ''
        if pid and pid in seen_products:
            continue
        if pid:
            seen_products.add(pid)
        items.append(
            {
                'product_id': pid or None,
                'product_name': item.product_name,
                'product_article': item.product_article,
                'quantity': item.quantity,
            }
        )

    existing = getattr(order, 'review', None)
    return {
        'order_id': str(order.id),
        'order_number': order.order_number,
        'status': order.status,
        'status_display': order.get_status_display(),
        'suggested_author_name': _format_public_author_name(order.customer_name),
        'city': order.delivery_city,
        'created_at': order.created_at.isoformat(),
        'items': items,
        'already_reviewed': existing is not None,
        'existing_review_status': existing.moderation_status if existing else '',
        'existing_review_status_display': existing.get_moderation_status_display() if existing else '',
        'existing_review_rating': existing.rating if existing else None,
    }


class ReviewCreateSerializer(serializers.Serializer):
    review_token = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    order_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    product_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    author_name = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    rating = serializers.IntegerField(min_value=1, max_value=5, required=True)
    comment = serializers.CharField(min_length=5, max_length=2000, required=True, allow_blank=False)

    def validate_comment(self, value: str) -> str:
        cleaned = (value or '').strip()
        if len(cleaned) < 5:
            raise serializers.ValidationError('Напишите хотя бы несколько слов в отзыве (минимум 5 символов).')
        return cleaned


class AdminReviewModerateSerializer(serializers.Serializer):
    moderation_status = serializers.ChoiceField(
        choices=CustomerReview.MODERATION_CHOICES,
        required=False,
    )
    admin_reply = serializers.CharField(max_length=2000, required=False, allow_blank=True)


class PublicReviewListCreateView(APIView):
    """
    GET /api/reviews/   -> public approved reviews + summary (average rating & star distribution)
    POST /api/reviews/  -> create a review for a real shipped/delivered order (via review_token OR customer JWT)
                           Always saved with moderation_status='pending'.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        base_qs = CustomerReview.objects.filter(
            moderation_status=CustomerReview.STATUS_APPROVED
        ).select_related('product', 'order')

        summary = _build_public_summary(base_qs)

        qs = base_qs
        product_param = (request.query_params.get('product') or '').strip()
        if product_param:
            qs = qs.filter(product_id=product_param)

        rating_param = (request.query_params.get('rating') or '').strip()
        if rating_param:
            if rating_param == 'low':
                qs = qs.filter(rating__lte=3)
            else:
                try:
                    rating_vals = [int(x) for x in rating_param.split(',') if x.strip().isdigit()]
                    if rating_vals:
                        qs = qs.filter(rating__in=rating_vals)
                except ValueError:
                    pass

        sort_param = (request.query_params.get('sort') or 'newest').strip().lower()
        if sort_param == 'highest':
            qs = qs.order_by('-rating', '-created_at')
        elif sort_param == 'lowest':
            qs = qs.order_by('rating', '-created_at')
        else:
            qs = qs.order_by('-created_at')

        reviews = list(qs[:200])
        return Response(
            {
                'summary': summary,
                'results': [_serialize_public_review(r) for r in reviews],
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        serializer = ReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        review_token = (data.get('review_token') or '').strip()
        order_id = data.get('order_id')

        order = None
        if review_token:
            order = (
                Order.objects.filter(review_token=review_token)
                .select_related('customer', 'review')
                .prefetch_related('items__product')
                .first()
            )
            if order is None:
                return Response(
                    {'detail': 'Ссылка для отзыва недействительна.'},
                    status=status.HTTP_404_NOT_FOUND,
                )
        else:
            # Authenticate customer via CustomerJWTAuthentication
            auth = CustomerJWTAuthentication()
            try:
                auth_result = auth.authenticate(request)
            except Exception:
                auth_result = None

            if not auth_result or not isinstance(auth_result[0], CustomerProfile):
                return Response(
                    {
                        'detail': (
                            'Оставить отзыв могут только клиенты с отправленным или доставленным заказом. '
                            'Войдите через Telegram или перейдите по кнопке из сообщения о доставке.'
                        )
                    },
                    status=status.HTTP_401_UNAUTHORIZED,
                )

            customer: CustomerProfile = auth_result[0]
            if not order_id:
                return Response(
                    {'detail': 'Выберите заказ, по которому хотите оставить отзыв.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            order = (
                Order.objects.filter(pk=order_id, customer=customer)
                .select_related('customer', 'review')
                .prefetch_related('items__product')
                .first()
            )
            if order is None:
                return Response(
                    {'detail': 'Заказ не найден.'},
                    status=status.HTTP_404_NOT_FOUND,
                )

        if order.status not in ELIGIBLE_REVIEW_STATUSES:
            return Response(
                {
                    'detail': (
                        'Оставить отзыв можно только после того, как заказ перейдёт в статус '
                        '«Отправлен» или «Доставлен».'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if CustomerReview.objects.filter(order=order).exists():
            return Response(
                {'detail': 'Вы уже оставили отзыв на этот заказ. Спасибо!'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Resolve product from order items (or selected product_id belonging to order)
        selected_product = None
        selected_product_name = ''
        requested_pid = data.get('product_id')
        order_items = list(order.items.select_related('product').all())
        if requested_pid:
            for item in order_items:
                if item.product_id == requested_pid:
                    selected_product = item.product
                    selected_product_name = item.product_name
                    break
            if not selected_product_name:
                prod = Product.objects.filter(pk=requested_pid).first()
                if prod:
                    selected_product = prod
                    selected_product_name = prod.name
        elif order_items:
            selected_product = order_items[0].product
            selected_product_name = order_items[0].product_name

        author_name = (data.get('author_name') or '').strip() or _format_public_author_name(order.customer_name)

        review = CustomerReview.objects.create(
            order=order,
            customer=order.customer,
            product=selected_product,
            product_name_snapshot=selected_product_name,
            author_name=author_name,
            author_city=(order.delivery_city or '').strip(),
            rating=data['rating'],
            comment=data['comment'],
            moderation_status=CustomerReview.STATUS_PENDING,
        )

        return Response(
            {
                'id': str(review.id),
                'moderation_status': review.moderation_status,
                'detail': 'Спасибо за ваш отзыв! Он отправлен на модерацию и появится на сайте после проверки менеджером.',
            },
            status=status.HTTP_201_CREATED,
        )


class ReviewInviteDetailView(APIView):
    """
    GET /api/reviews/invite/?token=<review_token>
    Resolves order context when customer taps '⭐ Оставить отзыв на сайте' in Telegram.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        token = (request.query_params.get('token') or '').strip()
        if not token:
            return Response(
                {'detail': 'Отсутствует токен приглашения.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order = (
            Order.objects.filter(review_token=token)
            .select_related('review')
            .prefetch_related('items__product')
            .first()
        )
        if order is None:
            return Response(
                {'detail': 'Ссылка для отзыва не найдена или устарела.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        if order.status not in ELIGIBLE_REVIEW_STATUSES:
            return Response(
                {'detail': 'Отзыв доступен для заказов со статусом «Отправлен» или «Доставлен».'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(_serialize_order_for_review(order), status=status.HTTP_200_OK)


class EligibleReviewOrdersView(APIView):
    """
    GET /api/reviews/eligible-orders/
    Returns shipped/delivered orders of the logged-in customer that do not yet have a review.
    """

    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsAuthenticatedCustomer]

    def get(self, request):
        orders = (
            Order.objects.filter(
                customer=request.user,
                status__in=ELIGIBLE_REVIEW_STATUSES,
                review__isnull=True,
            )
            .prefetch_related('items__product')
            .order_by('-created_at')
        )
        return Response(
            [_serialize_order_for_review(o) for o in orders],
            status=status.HTTP_200_OK,
        )


class AdminReviewListView(APIView):
    """
    GET /api/admin/reviews/?status=pending|approved|rejected|all
    Accessible to Sales Managers and Superadmins for review moderation.
    """

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get(self, request):
        counts = {
            'all': 0,
            CustomerReview.STATUS_PENDING: 0,
            CustomerReview.STATUS_APPROVED: 0,
            CustomerReview.STATUS_REJECTED: 0,
        }
        for row in CustomerReview.objects.values('moderation_status').annotate(cnt=Count('id')):
            st = row['moderation_status']
            cnt = int(row['cnt'])
            counts['all'] += cnt
            if st in counts:
                counts[st] = cnt

        status_param = (request.query_params.get('status') or CustomerReview.STATUS_PENDING).strip().lower()
        qs = CustomerReview.objects.select_related('order', 'customer', 'product', 'moderated_by')
        if status_param in (
            CustomerReview.STATUS_PENDING,
            CustomerReview.STATUS_APPROVED,
            CustomerReview.STATUS_REJECTED,
        ):
            qs = qs.filter(moderation_status=status_param)

        reviews = list(qs.order_by('-created_at')[:200])
        return Response(
            {
                'counts': counts,
                'results': [_serialize_admin_review(r) for r in reviews],
            },
            status=status.HTTP_200_OK,
        )


class AdminReviewDetailView(APIView):
    """
    PATCH /api/admin/reviews/<uuid:pk>/  -> approve / reject / reply (Sales Manager & Superadmin)
    DELETE /api/admin/reviews/<uuid:pk>/ -> delete review (Superadmin only)
    """

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def patch(self, request, pk):
        review = (
            CustomerReview.objects.filter(pk=pk)
            .select_related('order', 'customer', 'product', 'moderated_by')
            .first()
        )
        if review is None:
            return Response({'detail': 'Отзыв не найден.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = AdminReviewModerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        update_fields = ['updated_at']
        now = timezone.now()

        if 'moderation_status' in data:
            review.moderation_status = data['moderation_status']
            review.moderated_by = request.user
            review.moderated_at = now
            update_fields.extend(['moderation_status', 'moderated_by', 'moderated_at'])

        if 'admin_reply' in data:
            reply_text = data['admin_reply'].strip()
            review.admin_reply = reply_text
            review.admin_replied_at = now if reply_text else None
            update_fields.extend(['admin_reply', 'admin_replied_at'])

        review.save(update_fields=list(dict.fromkeys(update_fields)))
        return Response(_serialize_admin_review(review), status=status.HTTP_200_OK)

    def delete(self, request, pk):
        if not request.user.is_superuser:
            return Response(
                {'detail': 'Удалять отзывы может только суперадмин.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        review = CustomerReview.objects.filter(pk=pk).first()
        if review is None:
            return Response({'detail': 'Отзыв не найден.'}, status=status.HTTP_404_NOT_FOUND)

        review.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
