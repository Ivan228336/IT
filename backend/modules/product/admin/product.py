from django import forms
from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html

from modules.core.admin.mixins import RoleAdminMixin
from modules.product.models.product import Category, Product, Tag


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent")
    list_filter = ("parent",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    list_select_related = ("parent",)
    autocomplete_fields = ("parent",)


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


class ProductAdminForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = "__all__"

    def clean(self):
        cleaned = super().clean()
        status = cleaned.get("moderation_status")
        comment = (cleaned.get("moderation_comment") or "").strip()
        if status == Product.ModerationStatus.REJECTED and not comment:
            self.add_error("moderation_comment", "Укажите причину отклонения для автора")
        return cleaned


@admin.register(Product)
class ProductAdmin(RoleAdminMixin, admin.ModelAdmin):
    allowed_roles = ("Moderator", "Admin")
    form = ProductAdminForm

    # --- Отображение в списке ---
    list_display = (
        "title",
        "author",
        "category",
        "price",
        "moderation_badge",
        "created_at",
    )
    list_filter = ("moderation_status", "category", "created_at")
    search_fields = ("title", "description", "author__email", "author__username")

    list_select_related = ("author", "category")
    list_prefetch_related = ("tags",)
    autocomplete_fields = ("author", "category")
    filter_horizontal = ("tags",)
    readonly_fields = ("created_at", "updated_at", "moderated_at")

    fieldsets = (
        ("Основная информация", {
            "fields": ("title", "author", "category", "tags")
        }),
        ("Контент", {
            "fields": ("description", "file", "image")
        }),
        ("Модерация и цена", {
            "fields": ("price", "moderation_status", "moderation_comment", "moderated_at"),
            "classes": ("wide",)
        }),
        ("Системная информация", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )

    actions = ["approve_products", "reject_products"]

    @admin.action(description="✅ Одобрить выбранные продукты")
    def approve_products(self, request, queryset):
        updated = queryset.update(
            moderation_status=Product.ModerationStatus.APPROVED,
            moderated_at=timezone.now(),
        )
        self.message_user(request, f"{updated} продуктов успешно одобрено.")

    @admin.action(description="❌ Отклонить выбранные продукты")
    def reject_products(self, request, queryset):
        queryset.filter(moderation_comment="").update(moderation_comment="Отклонено модератором")
        updated = queryset.update(
            moderation_status=Product.ModerationStatus.REJECTED,
            moderated_at=timezone.now(),
        )
        self.message_user(request, f"{updated} продуктов отклонено.")

    def save_model(self, request, obj, form, change):
        if obj.moderation_status in (
            Product.ModerationStatus.APPROVED,
            Product.ModerationStatus.REJECTED,
        ) and not obj.moderated_at:
            obj.moderated_at = timezone.now()
        super().save_model(request, obj, form, change)

    # --- Красивые цветные бейджи для статуса ---
    @admin.display(description="Статус модерации", ordering="moderation_status")
    def moderation_badge(self, obj):
        colors = {
            Product.ModerationStatus.DRAFT: "#6c757d",     # Серый
            Product.ModerationStatus.PENDING: "#ffc107",   # Желтый
            Product.ModerationStatus.APPROVED: "#28a745",  # Зеленый
            Product.ModerationStatus.REJECTED: "#dc3545",  # Красный
        }
        color = colors.get(obj.moderation_status, "#000")
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 12px; font-weight: bold; font-size: 11px;">{}</span>',
            color,
            obj.get_moderation_status_display()
        )
