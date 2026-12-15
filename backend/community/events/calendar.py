"""Calendar feed and token endpoints."""

import logging
import secrets
from datetime import timedelta

import icalendar
from config.audit import AuditTarget, AuditTargetType, audit_log
from config.auth import gated_jwt
from django.conf import settings
from django.core.cache import caches
from django.db import DatabaseError
from django.db.models import Q
from django.http import HttpRequest, HttpResponse
from django.utils import timezone
from ninja import Router
from ninja.responses import Status
from pydantic import BaseModel
from users.models import CalendarFeedScope, MembershipStatus
from users.models import User as UserModel

from community.events.limited_access import event_viewer_for, is_limited, limited_access_event_q
from community.events.listing import filter_invite_only
from community.events.read_visibility import enforce_event_read_visibility
from community.models import (
    DEFAULT_EVENT_DURATION,
    Event,
    EventStatus,
    RSVPStatus,
    event_lookup_q,
)
from community.shared import authenticated_user, gated, optional_jwt
from community.validation import ValidationException

router = Router()


class CalendarTokenOut(BaseModel):
    token: str
    feed_url: str


def _build_feed_url(request: HttpRequest, token: str) -> str:
    return request.build_absolute_uri(f"/api/community/calendar/feed/?token={token}")


def _rotate_calendar_token(user: UserModel) -> None:
    user.calendar_token = secrets.token_urlsafe(32)
    user.save(update_fields=["calendar_token"])


@router.get("/calendar/token/", response={200: CalendarTokenOut}, auth=gated_jwt)
def get_calendar_token(request):
    user = request.auth
    if not user.calendar_token:
        _rotate_calendar_token(user)
    return Status(
        200,
        CalendarTokenOut(
            token=user.calendar_token,
            feed_url=_build_feed_url(request, user.calendar_token),
        ),
    )


@router.post("/calendar/token/", response={200: CalendarTokenOut}, auth=gated_jwt)
def generate_calendar_token(request):
    user = request.auth
    _rotate_calendar_token(user)
    return Status(
        200,
        CalendarTokenOut(
            token=user.calendar_token,
            feed_url=_build_feed_url(request, user.calendar_token),
        ),
    )


def _feed_events(user: UserModel):
    """Events for a subscription feed, after scope, type and limited-access filters.

    user(UserModel): the feed's subscriber
    return(QuerySet): active, non-TBD events from the last 30 days onward
    """
    cutoff = timezone.now() - timedelta(days=30)
    events = (
        Event.objects.filter(
            start_datetime__gte=cutoff,
            datetime_tbd=False,
            status=EventStatus.ACTIVE,
            is_partiful_import=False,
            is_legacy=False,
        )
        .select_related("created_by")
        .prefetch_related("co_hosts")
        .order_by("start_datetime")
    )

    mine = (
        Q(created_by=user)
        | Q(co_hosts=user)
        | Q(invited_users=user)
        | Q(
            rsvps__user=user,
            rsvps__status__in=[RSVPStatus.ATTENDING, RSVPStatus.MAYBE],
        )
    )

    # own events bypass the type filter
    excluded_types = (
        user.calendar_feed_excluded_types
        if isinstance(user.calendar_feed_excluded_types, list)
        else []
    )
    if excluded_types:
        events = events.exclude(Q(event_type__in=excluded_types) & ~mine).distinct()

    if user.calendar_feed_scope == CalendarFeedScope.MINE:
        events = events.filter(mine).distinct()

    if is_limited(user):
        events = events.filter(limited_access_event_q())

    return filter_invite_only(events, user, EventStatus.ACTIVE)


_feed_audit_cache = caches["ratelimit"]
_FEED_AUDIT_INTERVAL_SECONDS = 24 * 60 * 60
_USER_AGENT_MAX_LEN = 200


def _feed_user(token: str):
    user = UserModel.objects.filter(calendar_token=token).first()
    # Ignore tokens that are empty strings (not yet generated)
    if user is None or not user.calendar_token:
        return None
    return user


def _feed_block_reason(user: UserModel) -> MembershipStatus | None:
    # The feed carries member-only data, so it must stop when site access does.
    if user.archived_at is not None:
        return MembershipStatus.ARCHIVED
    if user.is_guidelines_paused:
        return MembershipStatus.GUIDELINES_PAUSED
    return None


def _audit_feed_fetch(request, user: UserModel, action: str, level: int, **details) -> None:
    """Audit a member's feed fetch at most once per action per day; calendar apps poll often."""
    try:
        if not _feed_audit_cache.add(
            f"calendar_feed_audit:{action}:{user.pk}", True, timeout=_FEED_AUDIT_INTERVAL_SECONDS
        ):
            return
    except DatabaseError:
        return
    user_agent = request.headers.get("User-Agent", "")[:_USER_AGENT_MAX_LEN]
    audit_log(
        level,
        action,
        request,
        target=AuditTarget(
            type=AuditTargetType.USER,
            id=str(user.pk),
            details={"user_id": str(user.pk), "user_agent": user_agent, **details},
        ),
    )


@router.get("/calendar/feed/", auth=None)
def calendar_feed(request, token: str = ""):
    if not token:
        return HttpResponse("Missing token.", status=403, content_type="text/plain")

    user = _feed_user(token)
    if user is None:
        return HttpResponse("Invalid token.", status=403, content_type="text/plain")

    if reason := _feed_block_reason(user):
        _audit_feed_fetch(request, user, "calendar_feed_blocked", logging.WARNING, reason=reason)
        return HttpResponse("Invalid token.", status=403, content_type="text/plain")
    _audit_feed_fetch(request, user, "calendar_feed_fetched", logging.INFO)

    cal = _new_calendar()
    cal.add("x-wr-calname", "PDA Events")

    for event in _feed_events(user):
        is_authed = event_viewer_for(user, event) is not None
        cal.add_component(_build_vevent(event, request, is_authed=is_authed))
    cal.add_missing_timezones()

    response = HttpResponse(_unfolded_ical(cal), content_type="text/calendar")
    response["Content-Disposition"] = 'inline; filename="pda-calendar.ics"'
    return response


# Public ("add to calendar"); a signed-in viewer gets the fields the event page shows them.
@router.get("/events/{event_id}/ics/", auth=optional_jwt)
def single_event_ics(request, event_id: str):
    try:
        event = (
            Event.objects.select_related("created_by")
            .prefetch_related("co_hosts")
            .get(event_lookup_q(event_id))
        )
    except Event.DoesNotExist:
        return HttpResponse("Event not found.", status=404, content_type="text/plain")

    viewer = event_viewer_for(authenticated_user(request.auth), event)

    try:
        enforce_event_read_visibility(event, viewer)
    except ValidationException as exc:
        return HttpResponse("Event not found.", status=exc.status_code, content_type="text/plain")

    cal = _new_calendar()
    cal.add_component(_build_vevent(event, request, is_authed=viewer is not None))
    cal.add_missing_timezones()

    response = HttpResponse(_unfolded_ical(cal), content_type="text/calendar")
    response["Content-Disposition"] = f'inline; filename="{_ics_filename(event)}"'
    return response


def _ics_filename(event) -> str:
    """Build a header-safe .ics filename from the event id.

    Uses the opaque event id rather than the (user-controlled) title to avoid
    CR/LF/quote header injection in Content-Disposition.
    """
    return f"event-{event.id}.ics"


def _unfolded_ical(cal: icalendar.Calendar) -> bytes:
    # Google Calendar links a folded URL only up to the fold (#2208); RFC 5545 folding is a SHOULD.
    return "".join(f"{line}\r\n" for line in cal.content_lines() if line).encode()


def _new_calendar() -> icalendar.Calendar:
    cal = icalendar.Calendar()
    cal.add("prodid", "-//PDA//PDA Calendar//EN")
    cal.add("version", "2.0")
    cal.add("x-wr-timezone", settings.COMMUNITY_TZ.key)
    return cal


def _build_vevent(event, request: HttpRequest, is_authed: bool):
    vevent = icalendar.Event()
    vevent.add("uid", f"{event.id}@pda")
    vevent.add("dtstamp", timezone.now())
    if event.start_datetime:
        # UTC times make iOS Calendar duplicate events in GMT (#1993).
        start = event.start_datetime.astimezone(settings.COMMUNITY_TZ)
        end = event.end_datetime or event.start_datetime + DEFAULT_EVENT_DURATION
        vevent.add("dtstart", start)
        vevent.add("dtend", end.astimezone(settings.COMMUNITY_TZ))
    vevent.add("summary", event.title)
    target_url = request.build_absolute_uri(f"/events/{event.slug or event.id}")
    desc = _event_ics_description(event, target_url, is_authed)
    if desc:
        vevent.add("description", desc)
    location = gated(event.location, "", is_authed)
    if location:
        vevent.add("location", location)
    return vevent


def _event_ics_description(event, target_url: str, is_authed: bool) -> str:
    """Description body for .ics events. The frontend's "add to calendar"
    button has its own builder; both must end with a `View on PDA: <url>`
    line so users can jump back to the event page (#347).

    whatsapp/partiful/other links are member-only and match the gating in
    `event_out` — anon callers never receive them (#445).
    """
    parts = []
    if event.description:
        parts.append(event.description)
    whatsapp = gated(event.whatsapp_link, "", is_authed)
    partiful = gated(event.partiful_link, "", is_authed)
    other = gated(event.other_link, "", is_authed)
    if whatsapp:
        parts.append(f"WhatsApp: {whatsapp}")
    if partiful:
        parts.append(f"Partiful: {partiful}")
    if other:
        parts.append(f"Link: {other}")
    parts.append(f"View on PDA: {target_url}")
    return "\n".join(parts)
