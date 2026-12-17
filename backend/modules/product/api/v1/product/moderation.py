from typing import Optional

from django.utils import timezone
from ninja import Query
from ninja.errors import HttpError

from ....models import Product

from modules.auth_service.utils.token import JWTBearers
from modules.core.utils.pagination import PaginationInput, PaginationOutput
from modules.product.api.v1.product.helpers import serialize_product
from modules.product.api.v1.product.router import product_router_general as router
from modules.product.api.v1.product.shemas import FullProductCardSchema, ModerateSchema
from modules.product.utils.access import is_moderator


@router.get("/moderation/", auth=JWTBearers(), response=PaginationOutput[FullProductCardSchema])
def get_products_for_moderation(
    request,
    pagination: Query[PaginationInput],
    moderation_status: Optional[str] = "PENDING",
):
    """Очередь модерации: по умолчанию продукты на модерации."""
    if not is_moderator(request.user):
        raise HttpError(403, "Недостаточно прав: требуется роль модератора")

    qs = Product.objects.select_related("category", "author").prefetch_related("tags")
    if moderation_status:
        qs = qs.filter(moderation_status=moderation_status)

    qs = qs.order_by("-created_at")
    total_items = qs.count()
    items = qs[pagination.offset : pagination.offset + pagination.limit]

    return PaginationOutput.from_models(
        items=[serialize_product(product, request.user) for product in items],
        total_items=total_items,
        pagination=pagination,
    )


@router.post("/id/{int:product_id}/moderate/", auth=JWTBearers(), response=FullProductCardSchema)
def moderate_product(request, product_id: int, data: ModerateSchema):
    """Модератор одобряет или отклоняет продукт с комментарием для автора."""
    if not is_moderator(request.user):
        raise HttpError(403, "Недостаточно прав: требуется роль модератора")

    product = (
        Product.objects.select_related("category", "author")
        .prefetch_related("tags")
        .filter(id=product_id)
        .first()
    )
    if not product:
        raise HttpError(404, "Продукт не найден")
    comment = data.comment.strip()
    if data.moderation_status == Product.ModerationStatus.REJECTED and not comment:
        raise HttpError(400, "При отклонении нужно указать причину")

    product.moderation_status = data.moderation_status
    product.moderation_comment = comment
    product.moderated_at = timezone.now()
    product.save(update_fields=["moderation_status", "moderation_comment", "moderated_at", "updated_at"])

    return serialize_product(product, request.user)
