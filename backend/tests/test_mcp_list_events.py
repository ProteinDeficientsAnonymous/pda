from datetime import timedelta

import pytest
from asgiref.sync import async_to_sync
from community.models import (
    AttendanceStatus,
    Event,
    EventFormat,
    EventStatus,
    EventTag,
    EventType,
    PageVisibility,
    RSVPStatus,
)
from django.utils import timezone
from mcp.server.auth.middleware.auth_context import auth_context_var
from mcp_gateway.server import pda_mcp
from users.models import User

from tests._events import make_rsvp
from tests._mcp_tool_helpers import run_tool, signed_in
from tests._public_rsvp_helpers import make_public_rsvper, make_tentative_member

pytestmark = pytest.mark.django_db


def _event(user, title, days=7, **fields):
    start = timezone.now() + timedelta(days=days)
    return Event.objects.create(title=title, created_by=user, start_datetime=start, **fields)


def _titles(user, **filters) -> list[str]:
    token = signed_in(user)
    try:
        result = async_to_sync(pda_mcp.call_tool)("list_events", {"filters": filters})
        assert result.structured_content is not None
        return [r["title"] for r in result.structured_content["events"]]
    finally:
        auth_context_var.reset(token)


def test_lists_everyones_events_upcoming_by_default(test_user):
    other = make_public_rsvper("+12025550199", "o@e.com")
    _event(other, "theirs", days=2)
    _event(test_user, "mine", days=3)
    _event(other, "past", days=-3)
    _event(other, "their draft", status=EventStatus.DRAFT)
    assert _titles(test_user) == ["theirs", "mine"]
    assert _titles(test_user, when="past") == ["past"]
    assert _titles(test_user, when="all") == ["theirs", "mine", "past"]


def test_hides_invite_only_events_you_are_not_on(test_user):
    member = User.objects.create_user(phone_number="+12025550401", password="pw-12345678")
    invite_only = {"visibility": PageVisibility.INVITE_ONLY}
    _event(test_user, "secret", days=1, **invite_only)
    _event(test_user, "invited", days=2, **invite_only).invited_users.add(member)
    assert _titles(member) == ["invited"]
    assert _titles(test_user) == ["secret", "invited"]


def test_non_member_sees_only_public_plus_official_and_club(test_user):
    tentative = make_tentative_member("+12025550177", "t@e.com")
    hidden = PageVisibility.MEMBERS_ONLY
    _event(test_user, "members", days=1, event_type=EventType.COMMUNITY, visibility=hidden)
    _event(test_user, "public", days=2, visibility=PageVisibility.PUBLIC)
    _event(test_user, "official", days=3, event_type=EventType.OFFICIAL, visibility=hidden)
    assert _titles(tentative) == ["public", "official"]


def test_filters_by_type_format_and_dates(test_user):
    walk = {"event_type": EventType.OFFICIAL, "event_format": EventFormat.WALK}
    _event(test_user, "old walk", days=-40, **walk)
    _event(test_user, "recent walk", days=-5, **walk)
    _event(test_user, "dinner", days=-5, event_type=EventType.OFFICIAL)
    _event(test_user, "club walk", days=-5, event_type=EventType.CLUB, event_format="walk")
    since = (timezone.localdate() - timedelta(days=30)).isoformat()
    official_walks = {"event_type": "official", "event_format": "walk", "when": "past"}
    assert _titles(test_user, **official_walks) == ["recent walk", "old walk"]
    assert _titles(test_user, **official_walks, start=since) == ["recent walk"]


def test_filters_by_tag_name_or_slug(test_user):
    tag = EventTag.objects.create(name="Potluck Night")
    _event(test_user, "tagged").tags.add(tag)
    _event(test_user, "untagged")
    assert _titles(test_user, tag="potluck night") == ["tagged"]
    assert _titles(test_user, tag=tag.slug) == ["tagged"]
    assert _titles(test_user, tag="nope") == []


@pytest.mark.parametrize("fixture", ["manage_events_user", "manage_users_user"])
def test_admins_get_attendance_counts(request, fixture, test_user):
    admin = request.getfixturevalue(fixture)
    event = _event(test_user, "past", days=-3)
    event.tags.add(*(EventTag.objects.create(name=name) for name in ("one", "two")))
    went, attended = {"attendance": AttendanceStatus.ATTENDED}, AttendanceStatus.ATTENDED
    make_rsvp(event, test_user, has_plus_one=True, plus_one_attendance=attended, **went)
    make_rsvp(event, admin, has_plus_one=True)
    make_rsvp(event, make_public_rsvper("+12025550199", "o@e.com"), RSVPStatus.CANT_GO, **went)

    [row] = run_tool(admin, "list_events", filters={"when": "past"})["events"]

    assert (row["attending_count"], row["attended_count"]) == (4, 3)


def test_members_do_not_get_attendance_counts(test_user):
    _event(test_user, "mine")
    [row] = run_tool(test_user, "list_events")["events"]
    assert not {"attending_count", "attended_count"} & row.keys()
