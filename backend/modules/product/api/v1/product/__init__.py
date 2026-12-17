from . import delete, download, get, moderation, my, patch, post, update_file  # noqa: F401
from .router import product_router_general as product_router

__all__ = ("product_router",)
