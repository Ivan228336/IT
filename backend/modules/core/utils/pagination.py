from math import inf
from typing import Self, TypeVar

from ninja import Field, Schema
from ninja.conf import settings
from pydantic.generics import GenericModel

T = TypeVar("T")


class Pagination(Schema):
    total_items: int
    offset: int
    limit: int


class PaginationInput(Schema):
    limit: int = Field(
        settings.PAGINATION_PER_PAGE,
        ge=1,
        le=(settings.PAGINATION_MAX_LIMIT if inf != settings.PAGINATION_MAX_LIMIT else None),
    )
    offset: int = Field(0, ge=0)


class PaginationOutput[T](GenericModel):
    items: list[T]
    pagination: Pagination

    @classmethod
    def from_models(cls, items: list[T], total_items: int, pagination: PaginationInput) -> Self:
        offset = pagination.offset
        limit: int = min(pagination.limit, settings.PAGINATION_MAX_LIMIT)
        return PaginationOutput(items=items, pagination=Pagination(total_items=total_items, offset=offset, limit=limit))
