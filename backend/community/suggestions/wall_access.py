from uuid import UUID

from django.db.models import Q, QuerySet
from users.models import User
from users.permissions import PermissionKey

from community.models import IdeaWall, WallNote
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


def note_for_viewer(user: User, note_id: UUID) -> WallNote:
    """return(WallNote): the note; 404 unless its wall is visible and it isn't hidden (managers see hidden ones)."""
    notes = WallNote.objects.select_related("wall").filter(
        id=note_id, wall__in=walls_visible_to(user)
    )
    if not can_manage_walls(user):
        notes = notes.filter(hidden_at__isnull=True)
    note = notes.first()
    if note is None:
        raise_validation(Code.IdeaWall.NOTE_NOT_FOUND, status_code=404)
    return note


def wall_invitee_ids(wall: IdeaWall) -> set[UUID]:
    """return(set[UUID]): active people invited directly or through a role; managers only count if invited."""
    invited = User.objects.filter(
        Q(idea_walls=wall) | Q(roles__idea_walls=wall),
        is_active=True,
        archived_at__isnull=True,
    )
    return set(invited.values_list("id", flat=True))
