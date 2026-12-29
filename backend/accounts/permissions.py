from rest_framework.permissions import BasePermission

from .models import CustomerProfile


class IsAuthenticatedCustomer(BasePermission):
    message = 'Требуется авторизация через Telegram.'

    def has_permission(self, request, view) -> bool:
        return isinstance(request.user, CustomerProfile)


class IsOnboardedCustomer(BasePermission):
    message = 'Завершите заполнение профиля перед оформлением заказа.'

    def has_permission(self, request, view) -> bool:
        return isinstance(request.user, CustomerProfile) and bool(
            request.user.onboarding_completed
        )


class IsSuperUser(BasePermission):
    message = 'Только главный администратор (суперадмин) может управлять аккаунтами админ-панели.'

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and getattr(user, 'is_authenticated', False) and getattr(user, 'is_superuser', False))
