from django.shortcuts import get_object_or_404
from ninja.errors import HttpError

from ....models import Product
from modules.auth_service.utils.token import JWTBearers
from modules.product.api.v1.product.router import product_router_general as router
from modules.product.api.v1.product.shemas import DeleteResponseSchema

@router.delete("/{product_id}/", auth=JWTBearers(), response=DeleteResponseSchema)
def delete_product(request, product_id: int):
    product = get_object_or_404(Product, id=product_id)
    
    # Проверка на авторство
    if product.author_id != request.user.id:
        raise HttpError(403, "Вы не являетесь автором этого продукта")
        
    product.delete()
    return {"success": True, "message": "Продукт успешно удален"}