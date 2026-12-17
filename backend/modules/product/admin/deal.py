from django import forms
from django.contrib import admin, messages
from django.utils.html import format_html

from modules.core.admin.mixins import RoleAdminMixin
from modules.product.models.deal import Deal


class DealAdminForm(forms.ModelForm):
    class Meta:
        model = Deal
        fields = "__all__"

    def clean(self):
        cleaned = super().clean()
        if self.instance.pk and self.instance.status == Deal.Status.DISPUTED:
            decision = cleaned.get("arbitrator_decision")
            comment = (cleaned.get("arbitrator_comment") or "").strip()
            if decision and not comment:
                self.add_error("arbitrator_comment", "Укажите комментарий для покупателя")
        return cleaned


@admin.register(Deal)
class DealAdmin(RoleAdminMixin, admin.ModelAdmin):
    """Карточка спора для арбитра: комментарий покупателя, решение и комментарий для покупателя."""
    allowed_roles = ("Arbitrator", "Admin")
    form = DealAdminForm

    list_display = (
        "id",
        "product",
        "buyer",
        "seller",
        "amount",
        "status_badge",
        "created_at",
        "resolved_at",
    )
    list_filter = ("status", "created_at")
    search_fields = (
        "product__title",
        "buyer__email",
        "buyer__username",
        "seller__email",
        "seller__username",
    )
    list_select_related = ("product", "buyer", "seller")

    fieldsets = (
        ("Сделка", {
            "fields": ("product", "buyer", "seller", "amount", "status_badge", "created_at", "updated_at"),
        }),
        ("Спор покупателя", {
            "fields": ("buyer_comment",),
        }),
        ("Решение арбитра", {
            "fields": ("arbitrator_decision", "arbitrator_comment", "resolved_by", "resolved_at"),
        }),
    )

    @staticmethod
    def _base_readonly():
        return [
            "product", "buyer", "seller", "amount", "status_badge",
            "buyer_comment", "created_at", "updated_at", "resolved_by", "resolved_at",
        ]

    def get_readonly_fields(self, request, obj=None):
        readonly = self._base_readonly()
        if obj is None or obj.status != Deal.Status.DISPUTED:
            readonly += ["arbitrator_decision", "arbitrator_comment"]
        return readonly

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if obj.status == Deal.Status.DISPUTED and obj.arbitrator_decision:
            try:
                obj.resolve(obj.arbitrator_decision, obj.arbitrator_comment, request.user)
            except ValueError as error:
                self.message_user(request, str(error), level=messages.ERROR)
                return
            self.message_user(
                request,
                "Решение сохранено: средства переведены, комментарий доступен покупателю.",
            )
            return
        super().save_model(request, obj, form, change)

    @admin.display(description="Статус", ordering="status")
    def status_badge(self, obj):
        colors = {
            Deal.Status.AWAITING_CONFIRMATION: "#0d6efd",
            Deal.Status.DISPUTED: "#ffc107",
            Deal.Status.COMPLETED: "#28a745",
            Deal.Status.REFUNDED: "#6c757d",
            Deal.Status.RESOLVED_SELLER: "#28a745",
        }
        color = colors.get(obj.status, "#000")
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 12px; font-weight: bold; font-size: 11px;">{}</span>',
            color,
            obj.get_status_display(),
        )
