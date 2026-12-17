from decimal import Decimal

from django.db.models import Sum
from ninja import Query

from ....models import Deal, Transaction, Wallet
from modules.auth_service.utils.token import JWTBearers
from modules.core.utils.pagination import PaginationInput, PaginationOutput
from modules.product.api.v1.wallet.router import wallet_router_general as router
from modules.product.api.v1.wallet.shemas import TransactionSchema, WalletSchema


def wallet_data(user):
    """Баланс пользователя и сумма средств, удерживаемых платформой по активным сделкам."""
    wallet = Wallet.get_for_user(user)
    frozen = (
        Deal.objects.filter(buyer=user, status__in=Deal.ACTIVE_STATUSES).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    return {"balance": wallet.balance, "frozen": frozen}


@router.get("/", auth=JWTBearers(), response=WalletSchema)
def get_wallet(request):
    """Текущий баланс и замороженные средства."""
    return wallet_data(request.user)


@router.get("/transactions/", auth=JWTBearers(), response=PaginationOutput[TransactionSchema])
def get_transactions(request, pagination: Query[PaginationInput]):
    """История операций по счёту."""
    qs = Transaction.objects.filter(user=request.user).order_by("-created_at", "-id")
    total_items = qs.count()
    items = qs[pagination.offset : pagination.offset + pagination.limit]

    return PaginationOutput.from_models(
        items=items,
        total_items=total_items,
        pagination=pagination,
    )
