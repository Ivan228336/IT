from typing import Literal, Optional

from django.db.models import Q
from ninja import Query
from ninja.errors import HttpError

from ....models import Deal
from modules.auth_service.utils.token import JWTBearers
from modules.core.utils.pagination import PaginationInput, PaginationOutput
from modules.product.api.v1.deal.router import deal_router_general as router
from modules.product.api.v1.deal.shemas import DealSchema
from modules.product.utils.access import is_arbitrator


def deals_queryset():
    return Deal.objects.select_related("product__category", "buyer", "seller")


def get_deal_for_user(deal_id: int, user):
    """Сделка, если пользователь её участник, арбитр, модератор или staff."""
    deal = deals_queryset().filter(id=deal_id).first()
    if not deal:
        raise HttpError(404, "Сделка не найдена")
    if (
        user.id not in (deal.buyer_id, deal.seller_id)
        and not (user.is_staff or is_arbitrator(user) or user.is_moderator)
    ):
        raise HttpError(403, "Нет доступа к сделке")
    return deal


@router.get("/", auth=JWTBearers(), response=PaginationOutput[DealSchema])
def get_deals(
    request,
    pagination: Query[PaginationInput],
    role: Optional[Literal["buyer", "seller"]] = None,
    status: Optional[str] = None,
):
    """Сделки пользователя: как покупателя и/или продавца."""
    qs = Deal.objects.select_related("product__category", "buyer", "seller")
    if role == "buyer":
        qs = qs.filter(buyer=request.user)
    elif role == "seller":
        qs = qs.filter(seller=request.user)
    else:
        qs = qs.filter(Q(buyer=request.user) | Q(seller=request.user))
    if status:
        qs = qs.filter(status=status)

    qs = qs.order_by("-created_at", "-id")
    total_items = qs.count()
    items = qs[pagination.offset : pagination.offset + pagination.limit]

    return PaginationOutput.from_models(
        items=items,
        total_items=total_items,
        pagination=pagination,
    )


@router.get("/disputes/", auth=JWTBearers(), response=PaginationOutput[DealSchema])
def get_disputes(request, pagination: Query[PaginationInput]):
    """Очередь арбитража: сделки со статусом DISPUTED (сначала старые)."""
    if not is_arbitrator(request.user):
        raise HttpError(403, "Недостаточно прав: требуется роль арбитра")

    qs = deals_queryset().filter(status=Deal.Status.DISPUTED).order_by("created_at", "id")
    total_items = qs.count()
    items = qs[pagination.offset : pagination.offset + pagination.limit]

    return PaginationOutput.from_models(
        items=items,
        total_items=total_items,
        pagination=pagination,
    )


@router.get("/{int:deal_id}/", auth=JWTBearers(), response=DealSchema)
def get_deal(request, deal_id: int):
    """Карточка сделки для покупателя, продавца и арбитра."""
    return get_deal_for_user(deal_id, request.user)
