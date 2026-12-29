from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.models import Permission
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken

from .models import AdminTelegramLink, TelegramAuthSession
from .permissions import IsSuperUser
from .serializers import TelegramExchangeSerializer

User = get_user_model()

MANAGER_APP_LABELS = ('catalog', 'orders', 'accounts', 'telegram_bot')


def assign_manager_permissions(user) -> None:
    """
    Grants a staff manager full Django Admin access to shop apps
    (catalog, orders, accounts, telegram_bot) without auth.User management rights.
    """
    perms = Permission.objects.filter(content_type__app_label__in=MANAGER_APP_LABELS)
    user.user_permissions.set(perms)


def serialize_admin_user(user) -> dict:
    link = AdminTelegramLink.objects.filter(user=user).first()
    return {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'is_staff': user.is_staff,
        'is_superuser': user.is_superuser,
        'is_active': user.is_active,
        'role': 'superuser' if user.is_superuser else 'manager',
        'telegram_user_id': link.telegram_user_id if link else None,
        'date_joined': user.date_joined.isoformat() if user.date_joined else None,
        'last_login': user.last_login.isoformat() if user.last_login else None,
    }


def generate_admin_tokens(user) -> dict[str, str]:
    refresh = RefreshToken.for_user(user)
    refresh['role'] = 'admin'
    return {
        'access': str(refresh.access_token),
        'refresh': str(refresh),
    }


def find_admin_by_telegram_id(telegram_user_id: int | None):
    if not telegram_user_id:
        return None
    link = (
        AdminTelegramLink.objects.select_related('user')
        .filter(
            telegram_user_id=telegram_user_id,
            user__is_active=True,
            user__is_staff=True,
        )
        .first()
    )
    return link.user if link else None


def _sync_telegram_link(user, telegram_user_id: int | None) -> None:
    if telegram_user_id is None:
        AdminTelegramLink.objects.filter(user=user).delete()
        return

    AdminTelegramLink.objects.update_or_create(
        user=user,
        defaults={'telegram_user_id': telegram_user_id},
    )


def _consume_admin_telegram_session(request, token: str) -> tuple[dict, int]:
    with transaction.atomic():
        session = (
            TelegramAuthSession.objects.select_for_update()
            .filter(session_token=token)
            .first()
        )
        if session is None:
            return {'status': 'not_found', 'detail': 'Сессия входа не найдена.'}, status.HTTP_404_NOT_FOUND

        if session.status == TelegramAuthSession.STATUS_CONSUMED:
            return {
                'status': TelegramAuthSession.STATUS_CONSUMED,
                'detail': 'Сессия входа уже использована.',
            }, status.HTTP_200_OK

        if session.is_expired and session.status != TelegramAuthSession.STATUS_VERIFIED:
            if session.status != TelegramAuthSession.STATUS_EXPIRED:
                session.status = TelegramAuthSession.STATUS_EXPIRED
                session.save(update_fields=['status'])
            return {
                'status': TelegramAuthSession.STATUS_EXPIRED,
                'detail': 'Время сессии входа истекло. Попробуйте снова.',
            }, status.HTTP_200_OK

        if session.status == TelegramAuthSession.STATUS_VERIFIED:
            if session.is_expired:
                session.status = TelegramAuthSession.STATUS_EXPIRED
                session.save(update_fields=['status'])
                return {
                    'status': TelegramAuthSession.STATUS_EXPIRED,
                    'detail': 'Время сессии входа истекло. Попробуйте снова.',
                }, status.HTTP_200_OK

            staff_user = find_admin_by_telegram_id(session.telegram_user_id)
            session.status = TelegramAuthSession.STATUS_CONSUMED
            session.save(update_fields=['status'])

            if staff_user is None:
                return {
                    'status': 'forbidden',
                    'detail': (
                        f'Telegram ID {session.telegram_user_id} не привязан ни к одному '
                        'активному администратору. Укажите Telegram ID в настройках аккаунта.'
                    ),
                }, status.HTTP_403_FORBIDDEN

            staff_user.last_login = timezone.now()
            staff_user.save(update_fields=['last_login'])
            # Also establish Django Admin session cookie so /administrator/ opens seamlessly
            login(request, staff_user, backend='django.contrib.auth.backends.ModelBackend')

            tokens = generate_admin_tokens(staff_user)
            return {
                'status': TelegramAuthSession.STATUS_VERIFIED,
                'access': tokens['access'],
                'refresh': tokens['refresh'],
                'user': serialize_admin_user(staff_user),
            }, status.HTTP_200_OK

        return {
            'status': session.status,
            'expires_at': session.expires_at.isoformat(),
        }, status.HTTP_200_OK


class AdminUserCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, required=True, allow_blank=False)
    password = serializers.CharField(min_length=8, max_length=128, required=True, write_only=True)
    email = serializers.EmailField(required=False, allow_blank=True, default='')
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default='')
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default='')
    is_superuser = serializers.BooleanField(required=False, default=False)
    telegram_user_id = serializers.IntegerField(required=False, allow_null=True, min_value=1, default=None)

    def validate_username(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Укажите логин.')
        if User.objects.filter(username__iexact=cleaned).exists():
            raise serializers.ValidationError('Пользователь с таким логином уже существует.')
        return cleaned

    def validate_telegram_user_id(self, value: int | None) -> int | None:
        if value is not None and AdminTelegramLink.objects.filter(telegram_user_id=value).exists():
            raise serializers.ValidationError('Этот Telegram ID уже привязан к другому администратору.')
        return value


class AdminUserUpdateSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False, allow_blank=True)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    password = serializers.CharField(min_length=8, max_length=128, required=False, allow_blank=True, write_only=True)
    is_superuser = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)
    telegram_user_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class AdminAuthMeView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response(serialize_admin_user(request.user), status=status.HTTP_200_OK)


class AdminAuthLogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        logout(request)
        return Response({'ok': True}, status=status.HTTP_200_OK)


class AdminTelegramStatusView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        token = (request.query_params.get('token') or '').strip()
        if not token:
            return Response({'detail': 'Параметр token обязателен.'}, status=status.HTTP_400_BAD_REQUEST)
        payload, http_status = _consume_admin_telegram_session(request, token)
        return Response(payload, status=http_status)


class AdminTelegramExchangeView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = TelegramExchangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload, http_status = _consume_admin_telegram_session(
            request, serializer.validated_data['token'].strip()
        )
        if http_status == status.HTTP_200_OK and payload.get('status') in (
            TelegramAuthSession.STATUS_EXPIRED,
            TelegramAuthSession.STATUS_CONSUMED,
        ):
            return Response(payload, status=status.HTTP_400_BAD_REQUEST)
        return Response(payload, status=http_status)


class AdminUsersListCreateView(APIView):
    authentication_classes = [JWTAuthentication]

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAdminUser(), IsSuperUser()]
        return [IsAdminUser()]

    def get(self, request):
        if not request.user.is_superuser:
            return Response(
                {
                    'me': serialize_admin_user(request.user),
                    'can_manage_admins': False,
                    'users': [],
                },
                status=status.HTTP_200_OK,
            )

        staff_users = (
            User.objects.filter(is_staff=True)
            .select_related('telegram_link')
            .order_by('-is_superuser', 'date_joined', 'username')
        )
        return Response(
            {
                'me': serialize_admin_user(request.user),
                'can_manage_admins': True,
                'users': [serialize_admin_user(u) for u in staff_users],
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        serializer = AdminUserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        is_superuser = data['is_superuser']
        if is_superuser:
            user = User.objects.create_superuser(
                username=data['username'],
                email=data['email'],
                password=data['password'],
                first_name=data['first_name'].strip(),
                last_name=data['last_name'].strip(),
            )
        else:
            user = User.objects.create_user(
                username=data['username'],
                email=data['email'],
                password=data['password'],
                first_name=data['first_name'].strip(),
                last_name=data['last_name'].strip(),
                is_staff=True,
                is_superuser=False,
            )
            assign_manager_permissions(user)

        if data.get('telegram_user_id') is not None:
            _sync_telegram_link(user, data['telegram_user_id'])

        return Response(serialize_admin_user(user), status=status.HTTP_201_CREATED)


class AdminUserDetailView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser, IsSuperUser]

    def patch(self, request, pk):
        target = User.objects.filter(pk=pk, is_staff=True).first()
        if target is None:
            return Response({'detail': 'Администратор не найден.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = AdminUserUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if target.pk == request.user.pk:
            if data.get('is_active') is False:
                return Response(
                    {'detail': 'Нельзя деактивировать собственный аккаунт.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if data.get('is_superuser') is False:
                return Response(
                    {'detail': 'Нельзя снять права суперадмина с собственного аккаунта.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if 'telegram_user_id' in data and data['telegram_user_id'] is not None:
            conflict = (
                AdminTelegramLink.objects.filter(telegram_user_id=data['telegram_user_id'])
                .exclude(user=target)
                .exists()
            )
            if conflict:
                return Response(
                    {'detail': 'Этот Telegram ID уже привязан к другому администратору.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if 'email' in data:
            target.email = data['email'].strip()
        if 'first_name' in data:
            target.first_name = data['first_name'].strip()
        if 'last_name' in data:
            target.last_name = data['last_name'].strip()
        if 'is_active' in data:
            target.is_active = data['is_active']
        if 'is_superuser' in data:
            target.is_superuser = data['is_superuser']
            target.is_staff = True
        if data.get('password'):
            target.set_password(data['password'])

        target.save()

        if not target.is_superuser:
            assign_manager_permissions(target)

        if 'telegram_user_id' in data:
            _sync_telegram_link(target, data['telegram_user_id'])

        return Response(serialize_admin_user(target), status=status.HTTP_200_OK)

    def delete(self, request, pk):
        target = User.objects.filter(pk=pk, is_staff=True).first()
        if target is None:
            return Response({'detail': 'Администратор не найден.'}, status=status.HTTP_404_NOT_FOUND)

        if target.pk == request.user.pk:
            return Response(
                {'detail': 'Нельзя удалить собственный аккаунт.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        target.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
