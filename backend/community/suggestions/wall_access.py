from uuid import UUID

from django.db.models import Q, QuerySet
from users.models import User
from users.permissions import PermissionKey

from community.models import IdeaWall
from community.validation import Code, raise_validation


def can_manage_walls(user: User) -> bool:
    return user.has_permission(PermissionKey.MANAGE_SUGGESTIONS)


def walls_visible_to(user: User) -> QuerySet[IdeaWall]:
    """return(QuerySet[IdeaWall]): walls the user is invited to (directly or by a role held now), or all of them for managers."""
    if can_manage_walls(user):
        return IdeaWall.objects.all()
    return IdeaWall.objects.filter(
        Q(invited_users=user) | Q(invited_roles__in=user.roles.all())
    ).distinct()


def wall_for_viewer(user: User, wall_id: UUID) -> IdeaWall:
    """return(IdeaWall): the wall; 404 when missing or the user isn't on it, so outsiders can't tell it exists."""
    wall = walls_visible_to(user).filter(id=wall_id).first()
    if wall is None:
        raise_validation(Code.IdeaWall.NOT_FOUND, status_code=404)
    return wall
