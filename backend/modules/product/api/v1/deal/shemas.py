from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from ninja import Schema

from modules.product.api.v1.product.shemas import CategorySchema


class DealProductSchema(Schema):
    id: int
    title: str
    price: Decimal
    category: CategorySchema


class DealUserSchema(Schema):
    id: int
    username: str
    email: str


class DealSchema(Schema):
    id: int
    product: DealProductSchema
    buyer: DealUserSchema
    seller: DealUserSchema
    amount: Decimal
    status: str
    status_display: str
    buyer_comment: str
    arbitrator_decision: str = ""
    arbitrator_comment: str = ""
    resolved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @staticmethod
    def resolve_status_display(obj):
        return obj.get_status_display()


class DealCreateSchema(Schema):
    product_id: int


class DealDisputeSchema(Schema):
    comment: str


class DealResolveSchema(Schema):
    decision: Literal["REFUND", "SELLER"]
    comment: str
