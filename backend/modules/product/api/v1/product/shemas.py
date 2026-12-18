from datetime import datetime
from decimal import Decimal
from typing import List, Literal, Optional

from ninja import Field, FilterSchema, Schema


class AuthorShortSchema(Schema):
    id: int
    username: str
    average_rating: float
    photo: Optional[str] = None

    @staticmethod
    def resolve_photo(obj):
        return obj.photo.url if obj.photo else None


class CategorySchema(Schema):
    id: int
    name: str
    slug: str
    parent_id: Optional[int] = None


class TagSchema(Schema):
    id: int
    name: str


# Краткая карточка (для списка товаров)
class ShortProductCardSchema(Schema):
    id: int
    title: str
    price: Decimal
    image: Optional[str] = None
    category: CategorySchema
    author: AuthorShortSchema

    @staticmethod
    def resolve_image(obj):
        return obj.image.url if obj.image else None


# Полная карточка (для страницы товара)
class FullProductCardSchema(Schema):
    id: int
    title: str
    description: str
    price: Decimal
    file: Optional[str] = None
    image: Optional[str] = None
    moderation_status: str
    moderation_comment: str = ""
    moderated_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    category: CategorySchema
    tags: List[TagSchema] = []
    author: AuthorShortSchema


class ProductCreateSchema(Schema):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    category_id: int
    tags: List[int] = []  # Передаем список ID тегов


# Редактирование (все поля опциональны)
class ProductUpdateSchema(Schema):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, min_length=1)
    price: Optional[Decimal] = Field(None, gt=0, max_digits=10, decimal_places=2)
    category_id: Optional[int] = None
    tags: Optional[List[int]] = None


# Решение модератора по продукту
class ModerateSchema(Schema):
    moderation_status: Literal["APPROVED", "REJECTED"]
    comment: str = ""


# Ответ на удаление
class DeleteResponseSchema(Schema):
    success: bool
    message: str


class ProductFilterSchema(FilterSchema):
    # q позволяет делать поиск по тексту (icontains)
    search: Optional[str] = Field(None, q="title__icontains")

    # Фильтрация по внешним ключам
    category_id: Optional[int] = None
    author_id: Optional[int] = None

    # Фильтрация по цене (gte - больше или равно, lte - меньше или равно)
    price_min: Optional[Decimal] = Field(None, q="price__gte")
    price_max: Optional[Decimal] = Field(None, q="price__lte")

    # Фильтрация по тегам (ManyToMany)
    tag_id: Optional[int] = Field(None, q="tags__id")
