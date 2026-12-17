from django.db import transaction

from ....models import Transaction, Wallet
from modules.auth_service.utils.token import JWTBearers
from modules.product.api.v1.wallet.get import wallet_data
from modules.product.api.v1.wallet.router import wallet_router_general as router
from modules.product.api.v1.wallet.shemas import DepositSchema, WalletSchema


@router.post("/deposit/", auth=JWTBearers(), response=WalletSchema)
def deposit(request, data: DepositSchema):
    """Пополнение счёта на сумму amount (учебное пополнение без платёжного шлюза)."""
    with transaction.atomic():
        wallet, _ = Wallet.objects.select_for_update().get_or_create(user=request.user)
        wallet.balance += data.amount
        wallet.save(update_fields=["balance"])
        wallet.add_transaction(data.amount, Transaction.Type.DEPOSIT, "Пополнение счёта")

    return wallet_data(request.user)
