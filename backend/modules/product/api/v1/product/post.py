from ninja import File
from ninja.files import UploadedFile

from ....models import Product

from modules.auth_service.utils.token import JWTBearers
from modules.product.api.v1.product.router import product_router_general as router
from modules.product.api.v1.product.shemas import FullProductCardSchema, ProductCreateSchema

from ninja import Form

@router.post("", auth=JWTBearers(), response=FullProductCardSchema)
def create_product(request, data: Form[ProductCreateSchema], file: File[UploadedFile] = None):
    author = request.user
    
    product = Product.objects.create(
        author=author,
        title=data.title,
        description=data.description,
        price=data.price,
        category_id=data.category_id,
        file=file,
        moderation_status=Product.ModerationStatus.PENDING
    )
    
   
    if data.tags:
        product.tags.set(data.tags)
        
    return product
