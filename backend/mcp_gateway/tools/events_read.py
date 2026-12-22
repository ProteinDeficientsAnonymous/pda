from collections import defaultdict
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from typing import Annotated, Any
from uuid import UUID

from asgiref.sync import sync_to_async
from community.events.crud import get_event as get_event_view
from community.events.description_templates import get_event_description_templates
from community.events.listing import filter_window, hosted_events_q, visible_events
from community.events.tags import list_event_tags as list_event_tags_view
from community.models import AttendanceStatus, Event, EventFormat, EventStatus, EventType
from community.models.event import is_past_q
from community.rsvps.counts import attendance_q, going_headcount_expr, plus_one_attendance_q
from django.conf import settings
from django.db.models import BooleanField, Case, Count, F, Q, QuerySet
from django.db.models import When as When_
from django.utils import timezone
from pydantic import BaseModel, Field
from pydantic_core import to_jsonable_python
from users.models import User
from users.permissions import PermissionKey

from mcp_gateway.event_templates import template_slots
from mcp_gateway.server import BASE_URL, current_user, pda_tool
from mcp_gateway.view_calls import call_view

_SUMMARY_FIELDS = (
    *("slug", "title", "status", "event_type", "visibility"),
    *("event_format", "start_datetime", "end_datetime", "datetime_tbd", "is_past"),
)


def _event_url(event: dict[str, Any]) -> str:
    return f"{BASE_URL}/events/{event['slug'] or event['id']}"


def _summary(event: Event) -> dict[str, Any]:
    row = {"id": str(event.id), **{key: getattr(event, key) for key in _SUMMARY_FIELDS}}
    tags = [tag.name for tag in event.tags.all()]
    return {**to_jsonable_python(row), "url": _event_url(row), "tags": tags}


_SHARED_TYPES = (EventType.OFFICIAL, EventType.CLUB)


class When(StrEnum):
    UPCOMING = "upcoming"
    PAST = "past"
    ALL = "all"


class EventFilters(BaseModel):
    mine: bool = Field(False, description="only events you created or co-host, drafts included")
    when: When = Field(When.UPCOMING, description="upcoming (and tbd), past, or all")
    event_type: EventType | None = Field(None, description="official, community or club")
    event_format: EventFormat | None = Field(None, description="e.g. walk or restaurant")
    tag: str | None = Field(None, description="tag name or slug, e.g. from get_event_options")
    start: date | None = Field(None, description="first day to include")
    end: date | None = Field(None, description="last day to include")


def _day_start(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=settings.COMMUNITY_TZ)


def _category_q(f: EventFilters) -> Q:
    q = Q()
    if f.event_type:
        q &= Q(event_type=f.event_type)
    if f.event_format:
        q &= Q(event_format=f.event_format)
    if f.tag:
        tagged = Event.objects.filter(Q(tags__name__iexact=f.tag) | Q(tags__slug__iexact=f.tag))
        q &= Q(pk__in=tagged.values("pk"))
    return q


def _filtered(user: User, f: EventFilters, share: bool) -> QuerySet[Event]:
    now = timezone.now()
    if f.mine:
        rows = Event.objects.filter(hosted_events_q(user, upcoming=f.when == When.UPCOMING))
    else:
        rows = visible_events(user)
        if f.when == When.UPCOMING:
            rows = rows.filter(~is_past_q(now))
    if f.when == When.PAST:
        rows = rows.filter(is_past_q(now))
    if share:
        rows = rows.filter(
            status=EventStatus.ACTIVE,
            event_type__in=_SHARED_TYPES,
            datetime_tbd=False,
            start_datetime__gte=now,
        )
    rows = rows.filter(_category_q(f))
    end = _day_start(f.end + timedelta(days=1)) if f.end else None
    start = _day_start(f.start) if f.start else None
    return filter_window(rows, start, end, include_imported=True)


def _admin_counts(user: User, events: list[Event]) -> dict[UUID, dict[str, int]]:
    """Going and attended headcounts by event id; empty for anyone but event and member managers."""
    keys = (PermissionKey.MANAGE_EVENTS, PermissionKey.MANAGE_USERS)
    if not any(user.has_permission(key) for key in keys):
        return {}
    attended = AttendanceStatus.ATTENDED
    rows = (
        Event.objects.filter(pk__in=[e.pk for e in events])
        .order_by()
        .values("pk")
        .annotate(
            attending_count=going_headcount_expr(),
            attended_count=Count("rsvps", filter=attendance_q(attended))
            + Count("rsvps", filter=plus_one_attendance_q(attended)),
        )
    )
    return {row.pop("pk"): row for row in rows}


def events_page(
    user: User, f: EventFilters, limit: int, offset: int, share: bool = False
) -> list[Event]:
    """Upcoming first, undated (tbd) last, then past newest first; id breaks ties for paging."""
    past = Case(
        When_(is_past_q(timezone.now()), then=True), default=False, output_field=BooleanField()
    )
    rows = (
        _filtered(user, f, share)
        .annotate(
            listed_past=past,
            upcoming_start=Case(
                When_(listed_past=False, datetime_tbd=False, then="start_datetime")
            ),
            past_start=Case(When_(listed_past=True, then="start_datetime")),
        )
        .order_by(
            "listed_past",
            F("upcoming_start").asc(nulls_last=True),
            F("past_start").desc(nulls_first=True),
            "id",
        )
        .select_related("club")
        .prefetch_related("tags")
    )
    return list(rows[offset : offset + limit + 1])


_SHARE_DAYS = 14


def _shareable(f: EventFilters) -> EventFilters:
    """Dated official and club events that haven't started; the next two weeks unless end is set."""
    end = f.end or timezone.localdate(timezone=settings.COMMUNITY_TZ) + timedelta(days=_SHARE_DAYS)
    return f.model_copy(update={"when": When.UPCOMING, "end": end})


@pda_tool(
    description=(
        "list events on the calendar as the website shows them to you, upcoming first, undated "
        "(tbd) last, past newest first. filter to events you host (mine, including your drafts), "
        "upcoming or past, an event type, format or tag, or a date range. use it to find an "
        "event's id. "
        "event and member managers also get attending_count (going rsvps) and attended_count "
        "(marked attended by a host; 0 can mean nobody marked it), both with plus-ones. "
        "share_text=true returns ready-to-share text instead: dated official and club events that "
        "haven't started, through end (default two weeks out), grouped by club (official ones "
        "under 'Official'); print it as is. "
        "results are paged: only fetch the next page (offset=next_offset) if you need more."
    )
)
async def list_events(
    filters: EventFilters | None = None,
    share_text: Annotated[bool, Field(description="return shareable text, not rows")] = False,
    limit: Annotated[int, Field(ge=1, le=50, description="events per page")] = 20,
    offset: Annotated[int, Field(ge=0, description="next_offset from the previous page")] = 0,
) -> dict[str, Any]:
    filters = filters or EventFilters()
    if share_text:
        filters = _shareable(filters)
    user = await current_user()
    rows = await sync_to_async(events_page)(user, filters, limit, offset, share_text)
    next_offset = offset + limit if len(rows) > limit else None
    if share_text:
        text = format_upcoming(rows[:limit]) or f"no upcoming events through {filters.end}"
        return {"text": text, "next_offset": next_offset}
    counts = await sync_to_async(_admin_counts)(user, rows[:limit])
    events = [{**_summary(e), **counts.get(e.pk, {})} for e in rows[:limit]]
    return {"events": events, "next_offset": next_offset}


@pda_tool(
    description="read one event's full details by id or slug, as the website shows them to you"
)
async def get_event(
    event: Annotated[str, Field(description="event id (uuid) or slug, e.g. from list_events")],
) -> dict[str, Any]:
    body = await call_view(get_event_view, await current_user(), event_id=event)
    return {**body, "url": _event_url(body)}


@pda_tool(
    description=(
        "get what you need to fill in an event: the existing tags (id, name, slug), and the "
        "official and club event description templates with their slots. official events "
        "start from official_walk when event_format is walk, otherwise official_non_walk; club "
        "events start from club. replace each "
        "[ALL CAPS] slot with the planner's details (ask for any you don't know) and keep the rest of "
        "the official copy word for word."
    )
)
async def get_event_options() -> dict[str, Any]:
    user = await current_user()
    templates = await call_view(get_event_description_templates, user)
    return {
        "tags": await call_view(list_event_tags_view, user),
        "templates": {
            name: {"text": text, "slots": template_slots(text)} for name, text in templates.items()
        },
    }


def _event_lines(event: Event) -> list[str]:
    day = event.start_datetime.astimezone(settings.COMMUNITY_TZ)
    where = f" @ {event.location}" if event.location else ""
    return [
        f"{day.month}/{day.day} {event.title}{where}",
        _event_url({"slug": event.slug, "id": event.id}),
    ]


def format_upcoming(events: list[Event]) -> str:
    """One block per club, or 'Official', in date order: a header, then date lines + urls."""
    groups: dict[str, list[str]] = defaultdict(list)
    for event in events:
        name = event.club.name if event.club else EventType(event.event_type).label
        groups[name].extend(_event_lines(event))
    return "\n\n".join("\n".join([name, *lines]) for name, lines in groups.items())
