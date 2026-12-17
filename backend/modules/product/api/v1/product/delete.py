from django.db.models import ProtectedError
from ninja.errors import HttpError

from ....models import Product

from modules.auth_service.utils.token import JWTBearers
from modules.product.api.v1.product.router import product_router_general as router
from modules.product.api.v1.product.shemas import DeleteResponseSchema


@router.delete("/{int:product_id}/", auth=JWTBearers(), response=DeleteResponseSchema)
def delete_product(request, product_id: int):
    product = Product.objects.filter(id=product_id).first()
    if not product:
        raise HttpError(404, "Продукт не найден")

    # Проверка на авторство
    if product.author_id != request.user.id:
        raise HttpError(403, "Вы не являетесь автором этого продукта")

    try:
        product.delete()
    except ProtectedError:
        raise HttpError(400, "Нельзя удалить продукт, по которому уже есть сделки")

    return {"success": True, "message": "Продукт успешно удален"}
