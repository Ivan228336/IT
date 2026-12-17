from datetime import datetime
from decimal import Decimal
from typing import Optional

from ninja import Field, Schema


class WalletSchema(Schema):
    balance: Decimal
    frozen: Decimal


class DepositSchema(Schema):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class TransactionSchema(Schema):
    id: int
    type: str
    type_display: str
    amount: Decimal
    comment: str
    deal_id: Optional[int] = None
    created_at: datetime

    @staticmethod
    def resolve_type_display(obj):
        return obj.get_type_display()
