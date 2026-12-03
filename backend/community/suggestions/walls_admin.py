import logging
from uuid import UUID

from config.audit import AuditTarget, AuditTargetType, audit_log
from config.auth import gated_jwt
from django.db.models import Count, Q, QuerySet
from django.utils import timezone
from ninja import Router
from ninja.responses import Status
from users.helpers import visible_name
from users.models import User
from users.permissions import PermissionKey

from community.models import IdeaWall
from community.shared import ErrorOut, require_permission
from community.suggestions.wall_admin_schemas import WallAdminOut, WallIn, WallInviteeOut
from community.validation import Code, raise_validation

router = Router()


def require_manage_walls(request, endpoint: str, wall_id: str = "") -> None:
    """Raise 403 before any lookup, so a denial says nothing about whether the wall exists."""
    require_permission(
        request,
        PermissionKey.MANAGE_SUGGESTIONS,
        endpoint=endpoint,
        action="manage_suggestions",
        target=AuditTarget(AuditTargetType.IDEA_WALL, wall_id),
    )


def admin_walls() -> QuerySet[IdeaWall]:
    return IdeaWall.objects.annotate(
        note_count=Count("notes", filter=Q(notes__hidden_at__isnull=True), distinct=True),
        hidden_count=Count("notes", filter=Q(notes__hidden_at__isnull=False), distinct=True),
    ).prefetch_related("invited_users", "invited_roles")


def load_admin_wall(wall_id: UUID) -> IdeaWall:
    wall = admin_walls().filter(id=wall_id).first()
    if wall is None:
        raise_validation(Code.IdeaWall.NOT_FOUND, status_code=404)
    return wall


def _invitee_out(user: User, viewer: User) -> WallInviteeOut:
    return WallInviteeOut(
        id=user.id,
        full_name=visible_name(user, viewer)[1],
        phone_number=user.phone_number if user.show_phone else "",
    )


def wall_admin_out(wall: IdeaWall, viewer: User) -> WallAdminOut:
    people = sorted(
        (_invitee_out(u, viewer) for u in wall.invited_users.all()),
        key=lambda p: (p.full_name, str(p.id)),
    )
    return WallAdminOut(
        id=wall.id,
        prompt=wall.prompt,
        closes_at=wall.closes_at,
        is_open=wall.is_open(),
        note_count=wall.note_count,  # ty: ignore[unresolved-attribute]
        hidden_count=wall.hidden_count,  # ty: ignore[unresolved-attribute]
        invited_users=people,
        invited_role_ids=sorted((r.id for r in wall.invited_roles.all()), key=str),
    )


def audit_wall(request, action: str, wall: IdeaWall, details: dict | None = None) -> None:
    target = AuditTarget(type=AuditTargetType.IDEA_WALL, id=str(wall.id), details=details)
    audit_log(logging.INFO, action, request, target=target)


@router.get(
    "/suggestions/admin/walls/",
    response={200: list[WallAdminOut], 403: ErrorOut},
    auth=gated_jwt,
)
def list_walls_admin(request):
    require_manage_walls(request, "list_walls_admin")
    walls = list(admin_walls().order_by("-created_at"))
    now = timezone.now()
    walls.sort(key=lambda w: not w.is_open(now))
    return Status(200, [wall_admin_out(w, request.auth) for w in walls])


@router.post(
    "/suggestions/admin/walls/",
    response={201: WallAdminOut, 400: ErrorOut, 403: ErrorOut},
    auth=gated_jwt,
)
def create_wall(request, payload: WallIn):
    require_manage_walls(request, "create_wall")
    if payload.closes_at is not None and payload.closes_at <= timezone.now():
        raise_validation(Code.Suggestion.CLOSES_AT_PAST, field="closes_at", status_code=400)
    wall = IdeaWall.objects.create(
        prompt=payload.prompt, closes_at=payload.closes_at, created_by=request.auth
    )
    audit_wall(request, "idea_wall_created", wall, {"prompt": wall.prompt})
    return Status(201, wall_admin_out(load_admin_wall(wall.id), request.auth))
