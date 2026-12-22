import pytest
from community.models import JoinRequest, JoinRequestStatus
from users.models import MembershipStatus

from tests._mcp_members_helpers import find_members, member_ids, member_totals
from tests._mcp_tool_helpers import run_tool, tool_error
from tests._public_rsvp_helpers import make_tentative_member

pytestmark = pytest.mark.django_db


@pytest.fixture
def tentative(db):
    return make_tentative_member("+12025550188", "t@e.com")


def test_find_members_lists_tentative_only_when_asked(manage_users_user, tentative):
    assert str(tentative.pk) not in member_ids(manage_users_user)

    rows = find_members(manage_users_user, filters={"status": ["tentative"]})["members"]

    assert [(r["id"], r["status"]) for r in rows] == [(str(tentative.pk), "tentative")]


def test_member_totals_still_counts_members_only(manage_users_user, tentative):
    totals = member_totals(manage_users_user)

    assert totals["total"] == 1
    assert "tentative" not in totals


def test_archive_member_archives_a_tentative_person(manage_users_user, tentative):
    args = {"member_id": str(tentative.pk)}
    token = run_tool(manage_users_user, "archive_member", **args)["confirm_token"]

    result = run_tool(manage_users_user, "archive_member", **args, confirm_token=token)

    assert result["archived"] is True
    tentative.refresh_from_db()
    assert tentative.membership_status == MembershipStatus.ARCHIVED
    assert JoinRequest.objects.get(user=tentative).status == JoinRequestStatus.CLOSED


@pytest.mark.parametrize(
    ("tool", "extra"),
    [("set_attendance_pause", {"paused": True}), ("set_member_roles", {"add_role_ids": ["x"]})],
)
def test_member_only_updates_say_the_person_is_tentative(manage_users_user, tentative, tool, extra):
    error = tool_error(manage_users_user, tool, member_id=str(tentative.pk), **extra)

    assert "is tentative" in error.lower()
