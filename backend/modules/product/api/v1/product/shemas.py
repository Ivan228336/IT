from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from ninja import Field, Schema, FilterSchema


class AuthorShortSchema(Schema):
    id: int
    username: str
    average_rating: float
    photo: Optional[str] = None

class CategorySchema(Schema):
    id: int
    name: str
    slug: str

class TagSchema(Schema):
    id: int
    name: str


# Краткая карточка (для списка товаров)
class ShortProductCardSchema(Schema):
    id: int
    title: str
    price: Decimal
    category: CategorySchema
    author: AuthorShortSchema
    # В будущем сюда можно добавить product_rating или превью-картинку

# Полная карточка (для страницы товара)
class FullProductCardSchema(Schema):
    id: int
    title: str
    description: str
    price: Decimal
    file: Optional[str] = None
    moderation_status: str
    created_at: datetime
    updated_at: datetime
    category: CategorySchema
    tags: List[TagSchema] = []
    author: AuthorShortSchema

# Создание (Обратите внимание: файл лучше передавать через multipart/form-data, 
# но если через JSON, то тут будет строка (URL или base64), поэтому UploadedFile выносим в ручку)
class ProductCreateSchema(Schema):
    title: str
    description: str
    price: Decimal
    category_id: int
    tags: List[int] = [] # Передаем список ID тегов

# Редактирование (все поля опциональны)
class ProductUpdateSchema(Schema):
    title: Optional[str] = None
    description: Optional[str] = None
    price: Optional[Decimal] = None
    category_id: Optional[int] = None
    tags: Optional[List[int]] = None
    moderation_status: Optional[str] = None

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
    
    # Фильтрация по статусу модерации
    moderation_status: Optional[str] = None
