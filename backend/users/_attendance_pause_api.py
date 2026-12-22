from datetime import datetime
from enum import StrEnum
from uuid import UUID

from community.validation import Code, raise_validation
from config.auth import gated_jwt
from django.db.models import QuerySet
from ninja.responses import Status
from pydantic import BaseModel

from users._attendance_pause import PauseImpact, pause_impact
from users._management import require_manage_users, validate_pause_allowed
from users._management import router as management_router
from users.models import MembershipEvent, MembershipStatus, User
from users.schemas import ErrorOut

router = management_router


class PauseRole(StrEnum):
    RSVP = "rsvp"
    HOSTING = "hosting"
    COHOST_INVITE = "cohost_invite"


class PauseOutcome(StrEnum):
    KEPT = "kept"
    REMOVED = "removed"
    DRAFTED = "drafted"
    RESCINDED = "rescinded"


_BUCKETS = {
    "kept_rsvps": (PauseRole.RSVP, PauseOutcome.KEPT),
    "removed_rsvps": (PauseRole.RSVP, PauseOutcome.REMOVED),
    "removed_hosting": (PauseRole.HOSTING, PauseOutcome.REMOVED),
    "drafted_events": (PauseRole.HOSTING, PauseOutcome.DRAFTED),
    "rescinded_invites": (PauseRole.COHOST_INVITE, PauseOutcome.RESCINDED),
}


class PauseImpactEventOut(BaseModel):
    id: str
    title: str
    start_datetime: datetime | None
    role: PauseRole
    outcome: PauseOutcome


class PausePreviewOut(BaseModel):
    events: list[PauseImpactEventOut]
    stripped_roles: list[str]
    clears_whatsapp: bool


def _preview_events(impact: PauseImpact) -> list[PauseImpactEventOut]:
    return [
        PauseImpactEventOut(
            id=str(event.pk),
            title=event.title,
            start_datetime=event.start_datetime,
            role=role,
            outcome=outcome,
        )
        for bucket, (role, outcome) in _BUCKETS.items()
        for event in getattr(impact, bucket)
    ]


@router.get(
    "/users/{user_id}/attendance-pause-preview/",
    response={200: PausePreviewOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut},
    auth=gated_jwt,
)
def attendance_pause_preview(request, user_id: UUID):
    require_manage_users(request, "attendance_paused_preview", str(user_id))
    user = _get_user(User.objects.members_or_archived(), user_id)
    validate_pause_allowed(user, request.auth, MembershipEvent.PAUSE_FOR_ATTENDANCE)
    return _preview(user, MembershipStatus.ATTENDANCE_PAUSED)


@router.get(
    "/users/{user_id}/guidelines-pause-preview/",
    response={200: PausePreviewOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut},
    auth=gated_jwt,
)
def guidelines_pause_preview(request, user_id: UUID):
    require_manage_users(request, "guidelines_paused_preview", str(user_id))
    user = _get_user(User.objects.managed_or_archived(), user_id)
    validate_pause_allowed(user, request.auth, MembershipEvent.PAUSE_FOR_GUIDELINES)
    return _preview(user, MembershipStatus.GUIDELINES_PAUSED)


def archive_preview(request, user_id: UUID):
    """Archiving releases what a guidelines pause does, but admins can be archived."""
    require_manage_users(request, "archive_preview", str(user_id))
    user = _get_user(User.objects.managed_or_archived(), user_id)
    return _preview(user, MembershipStatus.GUIDELINES_PAUSED)


def _get_user(previewable: QuerySet[User], user_id: UUID) -> User:
    try:
        return previewable.get(pk=user_id)
    except User.DoesNotExist:
        raise_validation(Code.User.NOT_FOUND, status_code=404)


def _preview(user: User, pause: MembershipStatus) -> Status:
    impact = pause_impact(user, pause)
    return Status(
        200,
        PausePreviewOut(
            events=_preview_events(impact),
            stripped_roles=impact.stripped_roles,
            clears_whatsapp=impact.clears_whatsapp,
        ),
    )
