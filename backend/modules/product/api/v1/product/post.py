from ninja import File, Form
from ninja.errors import HttpError
from ninja.files import UploadedFile

from ....models import Category, Product, Tag

from modules.auth_service.utils.token import JWTBearers
from modules.product.api.v1.product.helpers import serialize_product, validate_image
from modules.product.api.v1.product.router import product_router_general as router
from modules.product.api.v1.product.shemas import FullProductCardSchema, ProductCreateSchema


@router.post("/", auth=JWTBearers(), response=FullProductCardSchema)
def create_product(request, data: Form[ProductCreateSchema], file: File[UploadedFile] = None, image: File[UploadedFile] = None):
    """Создание объекта ИС: сразу уходит на модерацию."""
    validate_image(image)
    category = Category.objects.filter(id=data.category_id).first()
    if not category:
        raise HttpError(400, "Категория не найдена")

    tags = list(Tag.objects.filter(id__in=data.tags))
    if len(tags) != len(set(data.tags)):
        raise HttpError(400, "Некоторые теги не найдены")

    product = Product.objects.create(
        author=request.user,
        title=data.title,
        description=data.description,
        price=data.price,
        category=category,
        file=file,
        image=image,
        moderation_status=Product.ModerationStatus.PENDING,
    )
    product.tags.set(tags)

    return serialize_product(product, request.user)
