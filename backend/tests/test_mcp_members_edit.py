import pytest
from community.models import JoinRequest, JoinRequestStatus

from tests._mcp_tool_helpers import run_tool, tool_error, tool_names
from tests._public_rsvp_helpers import make_tentative_member
from tests._users import make_user

TOOL = "update_member"
pytestmark = pytest.mark.django_db


@pytest.fixture
def tentative(db):
    return make_tentative_member("+12025550188", "joe@example.ckm")


def _confirm(admin, person, **changes) -> dict:
    args = {"member_id": str(person.pk), "changes": changes}
    token = run_tool(admin, TOOL, **args)["confirm_token"]
    return run_tool(admin, TOOL, **args, confirm_token=token)


def test_needs_manage_users(db):
    assert TOOL not in tool_names(make_user())


def test_preview_changes_nothing(manage_users_user, tentative):
    preview = run_tool(
        manage_users_user, TOOL, member_id=str(tentative.pk), changes={"email": "joe@example.com"}
    )

    assert preview["changes"] == {"email": {"from": "joe@example.ckm", "to": "joe@example.com"}}
    tentative.refresh_from_db()
    assert tentative.email == "joe@example.ckm"


def test_updates_a_tentative_person_and_their_open_join_request(manage_users_user, tentative):
    result = _confirm(
        manage_users_user,
        tentative,
        first_name="Joe",
        email="joe@example.com",
        phone_number="+12025550189",
    )

    assert result["member"]["email"] == "joe@example.com"
    tentative.refresh_from_db()
    join_request = JoinRequest.objects.get(user=tentative)
    for row in (tentative, join_request):
        assert (row.first_name, row.email, row.phone_number) == (
            "Joe",
            "joe@example.com",
            "+12025550189",
        )


def test_a_members_old_join_request_is_left_alone(manage_users_user):
    member = make_user(email="old@example.com")
    join_request = JoinRequest.objects.create(
        phone_number=member.phone_number,
        email="old@example.com",
        user=member,
        status=JoinRequestStatus.APPROVED,
    )

    _confirm(manage_users_user, member, email="new@example.com")

    join_request.refresh_from_db()
    assert join_request.email == "old@example.com"


def test_refuses_a_phone_with_another_open_join_request(manage_users_user, tentative):
    JoinRequest.objects.create(phone_number="+12025550190", email="other@example.com")
    args = {"member_id": str(tentative.pk), "changes": {"phone_number": "+12025550190"}}
    token = run_tool(manage_users_user, TOOL, **args)["confirm_token"]

    assert "phone.already_exists" in tool_error(
        manage_users_user, TOOL, **args, confirm_token=token
    )
    tentative.refresh_from_db()
    assert tentative.phone_number == "+12025550188"


@pytest.mark.parametrize(
    ("changes", "message"), [({}, "give at least one"), ({"email": "nope"}, "email")]
)
def test_rejects_bad_input_before_issuing_a_token(manage_users_user, tentative, changes, message):
    assert message in tool_error(
        manage_users_user, TOOL, member_id=str(tentative.pk), changes=changes
    )
