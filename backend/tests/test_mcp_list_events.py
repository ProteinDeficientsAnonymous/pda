from datetime import timedelta

import pytest
from asgiref.sync import async_to_sync
from community.models import Event, EventFormat, EventStatus, EventType, PageVisibility
from django.utils import timezone
from mcp.server.auth.middleware.auth_context import auth_context_var
from mcp_gateway.server import pda_mcp
from users.models import User

from tests._mcp_tool_helpers import signed_in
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
