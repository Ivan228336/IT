from django.contrib import admin
from django.utils.html import format_html

from modules.core.admin.mixins import RoleAdminMixin
from modules.product.models.wallet import Transaction, Wallet


@admin.register(Wallet)
class WalletAdmin(RoleAdminMixin, admin.ModelAdmin):
    """Просмотр счетов пользователей."""
    allowed_roles = ("Admin",)

    list_display = ("user", "balance")
    search_fields = ("user__email", "user__username")
    list_select_related = ("user",)

    def get_readonly_fields(self, request, obj=None):
        return ("user", "balance")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Transaction)
class TransactionAdmin(RoleAdminMixin, admin.ModelAdmin):
    """Журнал движений средств."""
    allowed_roles = ("Admin",)

    list_display = ("id", "user", "type_badge", "amount", "deal", "comment", "created_at")
    list_filter = ("type", "created_at")
    search_fields = ("user__email", "user__username", "comment")
    list_select_related = ("user", "deal")
    ordering = ("-created_at", "-id")

    def get_readonly_fields(self, request, obj=None):
        return ("user", "type", "amount", "deal", "comment", "created_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Тип", ordering="type")
    def type_badge(self, obj):
        color = "#28a745" if obj.amount >= 0 else "#dc3545"
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color,
            obj.get_type_display(),
        )
