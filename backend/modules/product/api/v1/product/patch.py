from django.shortcuts import get_object_or_404
from ninja.errors import HttpError

from ....models import Product
from modules.auth_service.utils.token import JWTBearers
from modules.product.api.v1.product.router import product_router_general as router
from modules.product.api.v1.product.shemas import FullProductCardSchema, ProductUpdateSchema

@router.patch("/{product_id}/", auth=JWTBearers(), response=FullProductCardSchema)
def update_product(request, product_id: int, data: ProductUpdateSchema):
    product = get_object_or_404(Product, id=product_id)
    
    # Проверка на авторство (только автор может редактировать)
    if product.author_id != request.user.id:
        raise HttpError(403, "Вы не являетесь автором этого продукта")
    
    # Обновляем простые поля
    for attr, value in data.dict(exclude_unset=True).items():
        if attr != 'tags':
            setattr(product, attr, value)
    product.save()
    
    # Обновляем теги, если они переданы
    if data.tags is not None:
        product.tags.set(data.tags)
        
    return product