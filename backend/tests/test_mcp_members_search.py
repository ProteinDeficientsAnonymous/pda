import pytest

from tests._mcp_tool_helpers import run_tool
from tests._users import make_user


@pytest.mark.django_db
def test_search_members_returns_ids_and_names_for_any_member(test_user):
    guest = make_user(first_name="Robin", last_name="Oak")
    rows = run_tool(test_user, "search_members", query="robin")["result"]
    assert rows == [{"id": str(guest.pk), "name": "Robin Oak"}]
