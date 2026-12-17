from typing import List, Optional

from ninja import Schema

from modules.auth_service.utils.token import JWTBearers
from modules.core.models import User

from ..router import auth_user_router_general as router


class MeSchema(Schema):
    id: int
    username: str
    email: str
    photo: Optional[str] = None
    average_rating: float
    roles: List[str] = []
    is_moderator: bool
    is_arbitrator: bool

    @staticmethod
    def resolve_photo(obj: User):
        return obj.photo.url if obj.photo else None

    @staticmethod
    def resolve_roles(obj: User):
        return obj.roles_list


@router.get("/me/", auth=JWTBearers(), response=MeSchema)
def me(request):
    """Текущий пользователь, его роли и права (модератор/арбитр)."""
    return request.user
