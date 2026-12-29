from django.urls import path

from .admin_users_views import (
    AdminAuthLogoutView,
    AdminAuthMeView,
    AdminTelegramExchangeView,
    AdminTelegramStatusView,
    AdminUserDetailView,
    AdminUsersListCreateView,
)
from .views import (
    CustomerMeView,
    CustomerProfileUpdateView,
    CustomTokenRefreshView,
    TelegramAuthExchangeView,
    TelegramAuthInitView,
    TelegramAuthStatusView,
)

urlpatterns = [
    path('auth/telegram/init/', TelegramAuthInitView.as_view(), name='telegram-auth-init'),
    path('auth/telegram/status/', TelegramAuthStatusView.as_view(), name='telegram-auth-status'),
    path('auth/telegram/exchange/', TelegramAuthExchangeView.as_view(), name='telegram-auth-exchange'),
    path('auth/token/refresh/', CustomTokenRefreshView.as_view(), name='token-refresh'),
    path('auth/me/', CustomerMeView.as_view(), name='auth-me'),
    path('profile/', CustomerProfileUpdateView.as_view(), name='customer-profile'),
    path('admin/auth/me/', AdminAuthMeView.as_view(), name='admin-auth-me'),
    path('admin/auth/logout/', AdminAuthLogoutView.as_view(), name='admin-auth-logout'),
    path('admin/auth/telegram/status/', AdminTelegramStatusView.as_view(), name='admin-telegram-auth-status'),
    path('admin/auth/telegram/exchange/', AdminTelegramExchangeView.as_view(), name='admin-telegram-auth-exchange'),
    path('admin/users/', AdminUsersListCreateView.as_view(), name='admin-users-list-create'),
    path('admin/users/<int:pk>/', AdminUserDetailView.as_view(), name='admin-users-detail'),
]
