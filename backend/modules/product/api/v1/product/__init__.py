from ninja import Router

from ..product.get import router as get_router

product_router = Router()


product_router.add_router("", get_router)


__all__ = ("product_router",)
