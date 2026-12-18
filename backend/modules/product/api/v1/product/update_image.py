from ninja import File
from ninja.errors import HttpError
from ninja.files import UploadedFile

from ....models import Product

from modules.auth_service.utils.token import JWTBearers
from modules.product.api.v1.product.helpers import serialize_product, validate_image
from modules.product.api.v1.product.router import product_router_general as router
from modules.product.api.v1.product.shemas import FullProductCardSchema


@router.patch("/{int:product_id}/image/", auth=JWTBearers(), response=FullProductCardSchema)
def update_product_image(request, product_id: int, image: File[UploadedFile]):
    """Замена изображения продукта автором; одобренный или отклонённый продукт уходит на модерацию."""
    product = (
        Product.objects.select_related("category", "author")
        .prefetch_related("tags")
        .filter(id=product_id)
        .first()
    )
    if not product:
        raise HttpError(404, "Продукт не найден")

    if product.author_id != request.user.id:
        raise HttpError(403, "Вы не являетесь автором этого продукта")

    validate_image(image)
    product.image = image
    if product.moderation_status in (
        Product.ModerationStatus.APPROVED,
        Product.ModerationStatus.REJECTED,
    ):
        product.send_to_moderation()
    product.save(update_fields=[
        "image", "moderation_status", "moderation_comment", "moderated_at", "updated_at",
    ])

    return serialize_product(product, request.user)
