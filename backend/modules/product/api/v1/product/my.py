from typing import Optional

from ninja import Query

from ....models import Product

from modules.auth_service.utils.token import JWTBearers
from modules.core.utils.pagination import PaginationInput, PaginationOutput
from modules.product.api.v1.product.helpers import serialize_product
from modules.product.api.v1.product.router import product_router_general as router
from modules.product.api.v1.product.shemas import FullProductCardSchema


@router.get("/my/", auth=JWTBearers(), response=PaginationOutput[FullProductCardSchema])
def get_my_products(
    request,
    pagination: Query[PaginationInput],
    moderation_status: Optional[str] = None,
):
    """Продукты текущего автора со статусами и комментариями модератора."""
    qs = (
        Product.objects.filter(author=request.user)
        .select_related("category", "author")
        .prefetch_related("tags")
    )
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
