from django.urls import path

from .views import (
    AdminAuthLoginView,
    AdminTelegramSettingsView,
    AdminTelegramTestView,
    TelegramWebhookView,
)

urlpatterns = [
    path('telegram/webhook/', TelegramWebhookView.as_view(), name='telegram-webhook'),
    path('admin/auth/login/', AdminAuthLoginView.as_view(), name='admin-auth-login'),
    path('admin/telegram/settings/', AdminTelegramSettingsView.as_view(), name='admin-telegram-settings'),
    path('admin/telegram/test/', AdminTelegramTestView.as_view(), name='admin-telegram-test'),
]
