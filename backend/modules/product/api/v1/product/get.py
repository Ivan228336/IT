from django.shortcuts import get_object_or_404
from ninja import Query

from ....models import Product

from modules.product.api.v1.product.router import product_router_general as router
from modules.core.utils.pagination import PaginationOutput, PaginationInput
from modules.product.api.v1.product.shemas import ( 
    ShortProductCardSchema, FullProductCardSchema, 
    ProductFilterSchema
)


# --- ПОЛУЧЕНИЕ СПИСКА (Краткие карточки) ---
@router.get("/all/", response=PaginationOutput[ShortProductCardSchema])
def get_products(
    request, 
    filters: Query[ProductFilterSchema], 
    pagination: Query[PaginationInput]
):
    # 1. Базовый QuerySet (используем select_related для оптимизации N+1)
    qs = Product.objects.select_related('category', 'author').all()
    
    # 2. Применяем фильтры из FilterSchema (это встроенная магия Ninja)
    qs = filters.filter(qs)
    
    # 3. Пагинация
    total_items = qs.count()
    items = qs[pagination.offset : pagination.offset + pagination.limit]
    
    # 4. Возвращаем через схему пагинации
    return PaginationOutput.from_models(
        items=items, 
        total_items=total_items, 
        pagination=pagination
    )

# --- ПОЛУЧЕНИЕ ПОЛНОЙ КАРТОЧКИ ---
@router.get("/id/{product_id}/", response=FullProductCardSchema)
def get_product_detail(request, product_id: int):
    # prefetch_related для M2M (tags)
    product = get_object_or_404(
        Product.objects.select_related('category', 'author').prefetch_related('tags'), 
        id=product_id
    )
    return product
