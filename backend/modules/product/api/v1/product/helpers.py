from PIL import Image, UnidentifiedImageError
from ninja.errors import HttpError

from modules.product.utils.access import can_view_file


def serialize_product(product, user=None):
    """Собирает карточку продукта под права конкретного пользователя (ссылка на файл скрыта без доступа)."""
    if not user or not getattr(user, "is_authenticated", False):
        user = None
    return {
        "id": product.id,
        "title": product.title,
        "description": product.description,
        "price": product.price,
        "file": product.file.url if product.file and can_view_file(product, user) else None,
        "image": product.image.url if product.image else None,
        "moderation_status": product.moderation_status,
        "moderation_comment": product.moderation_comment,
        "moderated_at": product.moderated_at,
        "created_at": product.created_at,
        "updated_at": product.updated_at,
        "category": product.category,
        "tags": list(product.tags.all()),
        "author": product.author,
    }


def validate_image(upload):
    """Проверяет, что загруженный файл является изображением, и возвращает указатель в начало."""
    if upload is None:
        return
    try:
        Image.open(upload).verify()
    except (UnidentifiedImageError, OSError, ValueError):
        raise HttpError(400, "Файл не является изображением")
    finally:
        upload.seek(0)
