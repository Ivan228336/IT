from ninja import Router

from ..product.get import router as get_router
from ..product.post import router as create_router
from ..product.delete import router as delete_router
from ..product.patch import router as update_router
from ..product.update_file import router as update_file_router

product_router = Router()

product_router.add_router("", create_router)
product_router.add_router("", get_router)
product_router.add_router("", delete_router)
product_router.add_router("", update_file_router)
product_router.add_router("", update_router)


__all__ = ("product_router",)
