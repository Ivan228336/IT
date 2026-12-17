import os

from django.http import FileResponse
from ninja.errors import HttpError

from ....models import Product

from modules.auth_service.utils.token import JWTBearers
from modules.product.api.v1.product.router import product_router_general as router
from modules.product.utils.access import can_view_file, can_view_product


@router.get("/id/{int:product_id}/download/", auth=JWTBearers())
def download_product(request, product_id: int):
    """Скачивание файла ИС: автору, модерации и покупателю с оплаченной сделкой."""
    product = Product.objects.filter(id=product_id).first()
    if not product:
        raise HttpError(404, "Продукт не найден")

    if not can_view_product(product, request.user):
        raise HttpError(404, "Продукт не найден")
    if not product.file:
        raise HttpError(404, "У продукта нет файла")
    if not can_view_file(product, request.user):
        raise HttpError(403, "Нет доступа к файлу продукта")

    return FileResponse(
        product.file.open("rb"),
        as_attachment=True,
        filename=os.path.basename(product.file.name),
    )
