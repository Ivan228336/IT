from ninja.errors import HttpError

from ....models import Category, Product, Tag

from modules.auth_service.utils.token import JWTBearers
from modules.product.api.v1.product.helpers import serialize_product
from modules.product.api.v1.product.router import product_router_general as router
from modules.product.api.v1.product.shemas import FullProductCardSchema, ProductUpdateSchema


@router.patch("/{int:product_id}/", auth=JWTBearers(), response=FullProductCardSchema)
def update_product(request, product_id: int, data: ProductUpdateSchema):
    product = (
        Product.objects.select_related("category", "author")
        .prefetch_related("tags")
        .filter(id=product_id)
        .first()
    )
    if not product:
        raise HttpError(404, "Продукт не найден")

    # Проверка на авторство (только автор может редактировать)
    if product.author_id != request.user.id:
        raise HttpError(403, "Вы не являетесь автором этого продукта")

    updates = data.model_dump(exclude_unset=True)
    tags = updates.pop("tags", None)

    if "category_id" in updates:
        category = Category.objects.filter(id=updates.pop("category_id")).first()
        if not category:
            raise HttpError(400, "Категория не найдена")
        product.category = category

    if tags is not None:
        tags_objs = list(Tag.objects.filter(id__in=tags))
        if len(tags_objs) != len(set(tags)):
            raise HttpError(400, "Некоторые теги не найдены")
        product.tags.set(tags_objs)

    for attr, value in updates.items():
        setattr(product, attr, value)

    # Изменённый одобренный или отклонённый продукт снова уходит на модерацию
    if updates or tags is not None:
        if product.moderation_status in (
            Product.ModerationStatus.APPROVED,
            Product.ModerationStatus.REJECTED,
        ):
            product.send_to_moderation()

    product.save()
    return serialize_product(product, request.user)
