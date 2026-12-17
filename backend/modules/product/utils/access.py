from modules.product.models import Deal, Product


def is_authenticated(user) -> bool:
    return bool(user and user.is_authenticated)


def is_moderator(user) -> bool:
    """Проверка роли модератора."""
    return is_authenticated(user) and user.is_moderator


def is_arbitrator(user) -> bool:
    """Проверка роли арбитра."""
    return is_authenticated(user) and user.is_arbitrator


def can_view_product(product, user) -> bool:
    """Одобренные продукты видят все, остальные — только автор и модерация."""
    if product.moderation_status == Product.ModerationStatus.APPROVED:
        return True
    if not is_authenticated(user):
        return False
    return (
        product.author_id == user.id
        or user.is_staff
        or is_moderator(user)
        or is_arbitrator(user)
    )


def can_view_file(product, user) -> bool:
    """Файл ИС доступен автору, модерации и покупателю с оплаченной сделкой."""
    if not is_authenticated(user):
        return False
    if (
        product.author_id == user.id
        or user.is_staff
        or is_moderator(user)
        or is_arbitrator(user)
    ):
        return True
    return Deal.objects.filter(
        product=product, buyer=user, status__in=Deal.PAID_STATUSES
    ).exists()
