from django.shortcuts import get_object_or_404
from ninja import File
from ninja.files import UploadedFile
from ninja.errors import HttpError

from ....models import Product
from modules.auth_service.utils.token import JWTBearers
from modules.product.api.v1.product.router import product_router_general as router
from modules.product.api.v1.product.shemas import FullProductCardSchema

@router.patch("/{product_id}/file/", auth=JWTBearers(), response=FullProductCardSchema)
def update_product_file(request, product_id: int, file: File[UploadedFile]):
    product = get_object_or_404(Product, id=product_id)
    
    # Проверка на авторство
    if product.author_id != request.user.id:
        raise HttpError(403, "Вы не являетесь автором этого продукта")
        
    # Обновляем только поле file
    product.file = file
    # update_fields=['file'] позволяет Django обновить только одно поле в БД (оптимизация)
    product.save(update_fields=['file']) 
    
    return product