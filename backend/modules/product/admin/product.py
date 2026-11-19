from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.contrib.auth import get_user_model

from modules.product.models.product import Category, Tag, Product

User = get_user_model()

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


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    # --- Отображение в списке ---
    list_display = (
        "title", 
        "author", 
        "category", 
        "price", 
        "moderation_badge",  # Наш кастомный цветной статус
        "created_at"
    )
    list_filter = ("moderation_status", "category", "created_at")
    search_fields = ("title", "description", "author__email", "author__username")
    
    list_select_related = ("author", "category")
    list_prefetch_related = ("tags",)
    autocomplete_fields = ("author", "category")
    filter_horizontal = ("tags",)  # Красивое горизонтальное меню для ManyToMany
    readonly_fields = ("created_at", "updated_at")

    fieldsets = (
        ("Основная информация", {
            "fields": ("title", "author", "category", "tags")
        }),
        ("Контент", {
            "fields": ("description", "file")
        }),
        ("Модерация и цена", {
            "fields": ("price", "moderation_status"),
            "classes": ("wide",)  # Растягивает блок на всю ширину
        }),
        ("Системная информация", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)  # Скрывает блок в спойлер (сворачивает)
        }),
    )

    actions = ["approve_products", "reject_products"]

    @admin.action(description="✅ Одобрить выбранные продукты")
    def approve_products(self, request, queryset):
        updated = queryset.update(moderation_status=Product.ModerationStatus.APPROVED)
        self.message_user(request, f"{updated} продуктов успешно одобрено.")

    @admin.action(description="❌ Отклонить выбранные продукты")
    def reject_products(self, request, queryset):
        updated = queryset.update(moderation_status=Product.ModerationStatus.REJECTED)
        self.message_user(request, f"{updated} продуктов отклонено.")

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
