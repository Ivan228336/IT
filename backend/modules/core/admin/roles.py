from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.contrib.auth import get_user_model

from modules.core.models.user import UserRole, Role

User = get_user_model()


# Инлайн для управления ролями прямо из карточки пользователя
class UserRoleInline(admin.TabularInline):
    model = UserRole
    extra = 1
    autocomplete_fields = ("role",)


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "description")
    search_fields = ("name",)
    # Позволяет видеть, кому назначена роль
    list_filter = ("name",)


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)
    search_fields = ("user__email", "user__username", "role__name")
    list_select_related = ("user", "role")
    autocomplete_fields = ("user", "role")
