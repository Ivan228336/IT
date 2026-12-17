from ninja import Status
from ninja.errors import HttpError

from ....models import Deal, Product
from modules.auth_service.utils.token import JWTBearers
from modules.product.api.v1.deal.get import deals_queryset, get_deal_for_user
from modules.product.api.v1.deal.router import deal_router_general as router
from modules.product.api.v1.deal.shemas import (
    DealCreateSchema,
    DealDisputeSchema,
    DealResolveSchema,
    DealSchema,
)
from modules.product.utils.access import is_arbitrator


def reload_deal(deal_id: int):
    return deals_queryset().get(id=deal_id)


@router.post("/", auth=JWTBearers(), response={201: DealSchema})
def create_deal(request, data: DealCreateSchema):
    """Покупка объекта ИС: деньги списываются с баланса и удерживаются платформой."""
    product = Product.objects.select_related("category", "author").filter(id=data.product_id).first()
    if not product:
        raise HttpError(404, "Продукт не найден")

    try:
        deal = Deal.buy(request.user, product)
    except ValueError as error:
        raise HttpError(400, str(error))

    return Status(201, reload_deal(deal.id))


@router.post("/{int:deal_id}/confirm/", auth=JWTBearers(), response=DealSchema)
def confirm_deal(request, deal_id: int):
    """Покупатель подтверждает сделку: деньги уходят автору, покупатель получает доступ."""
    deal = get_deal_for_user(deal_id, request.user)
    if deal.buyer_id != request.user.id:
        raise HttpError(403, "Подтвердить сделку может только покупатель")

    try:
        deal.confirm()
    except ValueError as error:
        raise HttpError(400, str(error))

    return reload_deal(deal.id)


@router.post("/{int:deal_id}/dispute/", auth=JWTBearers(), response=DealSchema)
def dispute_deal(request, deal_id: int, data: DealDisputeSchema):
    """Покупатель открывает спор с комментарием: сделка уходит арбитру."""
    deal = get_deal_for_user(deal_id, request.user)
    if deal.buyer_id != request.user.id:
        raise HttpError(403, "Открыть спор может только покупатель")

    try:
        deal.dispute(data.comment)
    except ValueError as error:
        raise HttpError(400, str(error))

    return reload_deal(deal.id)


@router.post("/{int:deal_id}/resolve/", auth=JWTBearers(), response=DealSchema)
def resolve_deal(request, deal_id: int, data: DealResolveSchema):
    """Арбитр выносит решение по спору: REFUND — вернуть покупателю, SELLER — выплатить автору."""
    if not is_arbitrator(request.user):
        raise HttpError(403, "Недостаточно прав: требуется роль арбитра")

    deal = get_deal_for_user(deal_id, request.user)
    try:
        deal.resolve(data.decision, data.comment, request.user)
    except ValueError as error:
        raise HttpError(400, str(error))

    return reload_deal(deal.id)
