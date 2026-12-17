from typing import List

from django.db.models import QuerySet
from ninja import Query
from ninja.errors import HttpError

from ....models import Category, Product, Tag

from modules.auth_service.utils.token import get_optional_user
from modules.core.utils.pagination import PaginationInput, PaginationOutput
from modules.product.api.v1.product.helpers import serialize_product
from modules.product.api.v1.product.router import product_router_general as router
from modules.product.api.v1.product.shemas import (
    CategorySchema,
    FullProductCardSchema,
    ProductFilterSchema,
    ShortProductCardSchema,
    TagSchema,
)
from modules.product.utils.access import can_view_product


def approved_products_queryset() -> QuerySet:
    """Одобренные продукты для публичного каталога."""
    return (
        Product.objects.filter(moderation_status=Product.ModerationStatus.APPROVED)
        .select_related("category", "author")
    )


# --- ПОЛУЧЕНИЕ СПИСКА (Краткие карточки) ---
@router.get("/all/", response=PaginationOutput[ShortProductCardSchema])
def get_products(
    request,
    filters: Query[ProductFilterSchema],
    pagination: Query[PaginationInput],
):
    # 1. Базовый QuerySet (используем select_related для оптимизации N+1)
    qs = approved_products_queryset()

    # 2. Применяем фильтры из FilterSchema (это встроенная магия Ninja)
    qs = filters.filter(qs)

    # 3. Пагинация
    qs = qs.order_by("-created_at")
    total_items = qs.count()
    items = qs[pagination.offset : pagination.offset + pagination.limit]

    # 4. Возвращаем через схему пагинации
    return PaginationOutput.from_models(
        items=items,
        total_items=total_items,
        pagination=pagination,
    )


# --- ПОЛУЧЕНИЕ ПОЛНОЙ КАРТОЧКИ ---
@router.get("/id/{int:product_id}/", response=FullProductCardSchema)
def get_product_detail(request, product_id: int):
    # prefetch_related для M2M (tags)
    product = (
        Product.objects.select_related("category", "author")
        .prefetch_related("tags")
        .filter(id=product_id)
        .first()
    )
    user = get_optional_user(request) or request.user
    if not product or not can_view_product(product, user):
        raise HttpError(404, "Продукт не найден")
    return serialize_product(product, user)


# --- СПРАВОЧНИКИ ---
@router.get("/categories/", response=List[CategorySchema])
def get_categories(request):
    """Список категорий для формы создания и фильтров."""
    return Category.objects.all().order_by("name")


@router.get("/tags/", response=List[TagSchema])
def get_tags(request):
    """Список тегов для формы создания и фильтров."""
    return Tag.objects.all().order_by("name")
