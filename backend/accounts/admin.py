from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group, User
from unfold.admin import ModelAdmin, StackedInline
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from .models import AdminTelegramLink, CustomerProfile, TelegramAuthSession

# Re-register Django User & Group with Unfold UI so superadmin can manage admin accounts cleanly
admin.site.unregister(User)
admin.site.unregister(Group)


class AdminTelegramLinkInline(StackedInline):
    model = AdminTelegramLink
    can_delete = True
    extra = 0
    max_num = 1
    verbose_name = 'Привязка Telegram для входа в админ-панель'
    verbose_name_plural = 'Привязка Telegram для входа в админ-панель'


@admin.register(User)
class CustomUserAdmin(BaseUserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    inlines = [AdminTelegramLinkInline]
    list_display = (
        'username',
        'email',
        'telegram_id_display',
        'first_name',
        'last_name',
        'is_staff',
        'is_superuser',
        'is_active',
        'last_login',
    )
    list_filter = ('is_staff', 'is_superuser', 'is_active')

    @admin.display(description='Telegram ID')
    def telegram_id_display(self, obj: User):
        link = getattr(obj, 'telegram_link', None)
        return link.telegram_user_id if link else '—'


@admin.register(Group)
class CustomGroupAdmin(BaseGroupAdmin, ModelAdmin):
    pass


@admin.register(CustomerProfile)
class CustomerProfileAdmin(ModelAdmin):
    list_display = (
        'phone',
        'first_name',
        'last_name',
        'telegram_username',
        'telegram_user_id',
        'delivery_type',
        'delivery_city',
        'onboarding_completed',
        'last_login_at',
    )
    list_filter = ('onboarding_completed', 'delivery_type', 'delivery_city')
    search_fields = ('phone', 'first_name', 'last_name', 'telegram_username', 'telegram_user_id')
    readonly_fields = ('created_at', 'updated_at', 'last_login_at')
    ordering = ('-created_at',)


@admin.register(TelegramAuthSession)
class TelegramAuthSessionAdmin(ModelAdmin):
    list_display = (
        'session_token',
        'status',
        'telegram_user_id',
        'telegram_username',
        'phone',
        'expires_at',
        'verified_at',
        'created_at',
    )
    list_filter = ('status',)
    search_fields = ('session_token', 'phone', 'telegram_username', 'telegram_user_id')
    readonly_fields = ('created_at', 'verified_at')
    ordering = ('-created_at',)
