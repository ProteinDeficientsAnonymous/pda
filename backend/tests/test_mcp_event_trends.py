from datetime import datetime, timedelta

import pytest
from community.models import AttendanceStatus, EventStatus, EventType, RSVPStatus
from django.conf import settings
from django.utils import timezone

from tests._events import make_event, make_rsvp
from tests._mcp_members_helpers import make_member
from tests._mcp_tool_helpers import run_tool, tool_error, tool_names
from tests._public_rsvp_helpers import make_public_rsvper

pytestmark = pytest.mark.django_db

ATTENDED = AttendanceStatus.ATTENDED
NY = settings.COMMUNITY_TZ


def _event(days_ago: float, event_type: str = EventType.OFFICIAL, **fields):
    return make_event(
        start_datetime=timezone.now() - timedelta(days=days_ago), event_type=event_type, **fields
    )


def test_hidden_and_forbidden_without_permission(test_user):
    assert "event_trends" not in tool_names(test_user)
    assert "permission" in tool_error(test_user, "event_trends")


@pytest.mark.parametrize("fixture", ["manage_events_user", "manage_users_user"])
def test_either_permission_may_use_it(request, fixture):
    assert "event_trends" in tool_names(request.getfixturevalue(fixture))


def test_counts_per_type_with_unmarked_events_and_public_rsvps(manage_events_user):
    a, b, public = make_member(), make_member(), make_public_rsvper("+12025559001", "n@e.com")
    official = _event(10)
    unmarked_club = _event(12, EventType.CLUB)
    community = _event(11, EventType.COMMUNITY)
    for user in (a, b, public):
        make_rsvp(official, user, attendance=ATTENDED)
    make_rsvp(_event(12), make_member(), has_plus_one=True, plus_one_attendance=ATTENDED)
    make_rsvp(_event(0.01), a, attendance=ATTENDED)
    make_rsvp(unmarked_club, a)
    make_rsvp(community, a, attendance=ATTENDED)
    make_rsvp(_event(5, status=EventStatus.CANCELLED), a, attendance=ATTENDED)
    make_rsvp(_event(5, status=EventStatus.DRAFT), a, attendance=ATTENDED)
    make_rsvp(_event(400), a, attendance=ATTENDED)

    total = run_tool(manage_events_user, "event_trends", days=60, bucket="month")["total"]

    assert total["official"] == {
        "events": 2,
        "events_without_attendance_marked": 0,
        "attended": 4,
        "unique_attended_members": 2,
        "avg_attended_per_marked_event": 2.0,
        "going_headcount": 5,
    }
    assert total["club"]["events"] == 1
    assert total["club"]["events_without_attendance_marked"] == 1
    assert total["club"]["attended"] == 0
    assert total["club"]["going_headcount"] == 1
    assert total["club"]["avg_attended_per_marked_event"] is None
    assert (total["community"]["events"], total["community"]["attended"]) == (1, 1)


def test_marked_needs_an_attended_mark_or_a_going_no_show(manage_events_user):
    didnt_go = {"attendance": AttendanceStatus.DIDNT_GO}
    _event(10)
    make_rsvp(_event(10), make_member(), RSVPStatus.CANT_GO, **didnt_go)
    make_rsvp(_event(10), make_member(), RSVPStatus.CANT_GO, attendance=ATTENDED)
    make_rsvp(_event(10), make_member(), **didnt_go)
    make_rsvp(_event(10), make_member())

    official = run_tool(manage_events_user, "event_trends", days=60)["total"]["official"]

    assert official["events"] == 5
    assert official["events_without_attendance_marked"] == 1
    assert official["avg_attended_per_marked_event"] == 0.5


def _freeze(monkeypatch, *when: int):
    now = datetime(*when, tzinfo=NY)
    monkeypatch.setattr(timezone, "now", lambda: now)


def _official_counts(user, key, **arguments):
    buckets = run_tool(user, "event_trends", **arguments)["buckets"]
    return {b["bucket"]: b["official"][key] for b in buckets}


def test_window_snaps_to_whole_buckets_and_zero_fills(manage_users_user, monkeypatch):
    _freeze(monkeypatch, 2026, 11, 20, 12)
    first = make_event(start_datetime=datetime(2026, 9, 1, 9, tzinfo=NY), event_type="official")
    make_event(start_datetime=datetime(2026, 8, 31, 9, tzinfo=NY), event_type="official")
    make_rsvp(first, make_member(), attendance=ATTENDED)

    months = _official_counts(manage_users_user, "attended", days=60)
    weeks = _official_counts(manage_users_user, "events", days=80, bucket="week")

    assert months == {"2026-09": 1, "2026-10": 0, "2026-11": 0}
    assert list(weeks)[:2] == ["2026-08-31", "2026-09-07"]
    assert list(weeks)[-1] == "2026-11-16"
    assert (weeks["2026-08-31"], sum(weeks.values())) == (2, 2)


def test_buckets_by_new_york_date(manage_users_user, monkeypatch):
    _freeze(monkeypatch, 2026, 11, 20, 12)
    make_event(start_datetime=datetime(2026, 10, 31, 21, tzinfo=NY), event_type="official")

    assert _official_counts(manage_users_user, "events", days=30) == {"2026-10": 1, "2026-11": 0}


def test_empty_window_has_zeroed_shape(manage_events_user):
    body = run_tool(manage_events_user, "event_trends", days=1)

    assert set(body["total"]) == {"official", "club", "community"}
    assert all(b["club"]["events"] == 0 for b in body["buckets"])


def test_crossover_counts_members_by_event_types_attended(manage_events_user):
    official, club = _event(10), _event(12, EventType.CLUB)
    old_official = _event(400)
    both, official_only, club_only, lapsed, unmarked, community = (make_member() for _ in range(6))
    public = make_public_rsvper("+12025559001", "n@e.com")
    for user in (both, official_only, public):
        make_rsvp(official, user, attendance=ATTENDED)
    for user in (both, club_only, lapsed, public):
        make_rsvp(club, user, attendance=ATTENDED)
    make_rsvp(_event(11, EventType.CLUB), club_only, attendance=ATTENDED)
    make_rsvp(old_official, lapsed, attendance=ATTENDED)
    make_rsvp(club, unmarked)
    make_rsvp(_event(5, EventType.COMMUNITY), community, attendance=ATTENDED)
    make_rsvp(_event(5, status=EventStatus.CANCELLED), club_only, attendance=ATTENDED)

    body = run_tool(manage_events_user, "event_trends", days=60)

    assert body["crossover"] == {
        "official_only": 1,
        "club_only": 2,
        "both": 1,
        "club_only_never_official": 1,
    }
    assert body["total"]["official"]["unique_attended_members"] == 2
    assert body["total"]["club"]["unique_attended_members"] == 3
