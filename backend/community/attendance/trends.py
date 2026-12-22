from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db.models import Count, DateField, Q, QuerySet
from django.db.models.functions import TruncMonth, TruncWeek
from django.utils import timezone
from users.models import MEMBER_OR_ARCHIVED

from community.attendance.analytics import qualifying_attendance_q
from community.models import AttendanceStatus, Event, EventRSVP, EventType
from community.models.event import is_past_q
from community.rsvps.counts import (
    attendance_q,
    going_headcount_expr,
    going_q,
    no_show_q,
    plus_one_attendance_q,
    plus_one_no_show_q,
    reportable_events_q,
)

MAX_WINDOW_DAYS = 730
_TRUNC = {"month": TruncMonth, "week": TruncWeek}
_EMPTY = {"events": 0, "marked": 0, "markable": 0, "attended": 0, "members": 0, "going": 0}


def _bucket_start(day: date, bucket: str) -> date:
    return day.replace(day=1) if bucket == "month" else day - timedelta(days=day.weekday())


def _bucket_starts(first: date, last: date, bucket: str) -> list[date]:
    starts = []
    while first <= last:
        starts.append(first)
        first = _bucket_start(first + timedelta(days=32 if bucket == "month" else 7), bucket)
    return starts


def _tallies(events: QuerySet[Event], *group: str) -> dict[tuple, dict[str, int]]:
    """Tallies per event type, keyed by the `group` values then the type."""
    attended = attendance_q(AttendanceStatus.ATTENDED)
    guest_attended = plus_one_attendance_q(AttendanceStatus.ATTENDED)
    marked = attended | guest_attended | no_show_q() | plus_one_no_show_q()
    member = Q(rsvps__user__membership_status__in=MEMBER_OR_ARCHIVED)
    keys = (*group, "event_type")
    rows = (
        events.order_by()
        .values(*keys)
        .annotate(
            events=Count("pk", distinct=True),
            marked=Count("pk", distinct=True, filter=marked),
            markable=Count("pk", distinct=True, filter=marked | going_q()),
            attended=Count("rsvps", filter=attended) + Count("rsvps", filter=guest_attended),
            members=Count("rsvps__user", distinct=True, filter=attended & member),
            going=going_headcount_expr(),
        )
    )
    return {tuple(row.pop(key) for key in keys): row for row in rows}


def _by_type(tallies: dict[tuple, dict[str, int]], *group: date) -> dict[str, dict[str, Any]]:
    return {t: _render(tallies.get((*group, t), _EMPTY)) for t in EventType.values}


def _render(row: dict[str, int]) -> dict[str, Any]:
    marked = row["marked"]
    return {
        "events": row["events"],
        "events_without_attendance_marked": row["markable"] - marked,
        "attended": row["attended"],
        "unique_attended_members": row["members"],
        "avg_attended_per_marked_event": round(row["attended"] / marked, 1) if marked else None,
        "going_headcount": row["going"],
    }


def _crossover(lo: datetime, now: datetime) -> dict[str, int]:
    """Unique members by which of official and club events they attended since `lo`."""
    attended = EventRSVP.objects.filter(
        qualifying_attendance_q(), user__membership_status__in=MEMBER_OR_ARCHIVED
    )
    in_window = attended.filter(is_past_q(now, "event__"), event__start_datetime__gte=lo)

    def users(rsvps: QuerySet[EventRSVP], event_type: str) -> set[UUID]:
        return set(rsvps.filter(event__event_type=event_type).values_list("user_id", flat=True))

    official, club = users(in_window, EventType.OFFICIAL), users(in_window, EventType.CLUB)
    ever_official = users(attended, EventType.OFFICIAL)
    return {
        "official_only": len(official - club),
        "club_only": len(club - official),
        "both": len(official & club),
        "club_only_never_official": len(club - ever_official),
    }


def event_trends(days: int, bucket: str) -> dict[str, Any]:
    """Counts of events and attendance per bucket and event type.

    days(int): window length, ending now, stretched back to the start of its first bucket
    bucket(str): "week" (monday start) or "month"
    return(dict): per-bucket and total tallies by event type, empty buckets zeroed, plus crossover
    """
    now = timezone.now()
    today = timezone.localdate(now, settings.COMMUNITY_TZ)
    first = _bucket_start(today - timedelta(days=days), bucket)
    lo = datetime.combine(first, time.min, tzinfo=settings.COMMUNITY_TZ)
    events = Event.objects.filter(reportable_events_q(""), is_past_q(now), start_datetime__gte=lo)
    trunc = _TRUNC[bucket]("start_datetime", tzinfo=settings.COMMUNITY_TZ, output_field=DateField())
    bucketed = _tallies(events.annotate(bucket_start=trunc), "bucket_start")
    return {
        "window_start": first.isoformat(),
        "bucket": bucket,
        "buckets": [
            {
                "bucket": f"{start:%Y-%m}" if bucket == "month" else start.isoformat(),
                **_by_type(bucketed, start),
            }
            for start in _bucket_starts(first, today, bucket)
        ],
        "total": _by_type(_tallies(events)),
        "crossover": _crossover(lo, now),
    }
