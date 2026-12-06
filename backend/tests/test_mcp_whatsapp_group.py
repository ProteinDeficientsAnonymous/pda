import pytest
from audit.models import AuditLogEntry
from community.models import WhatsAppGroupNumber

from tests._mcp_tool_helpers import run_tool, tool_names
from tests._users import make_user

TOOL = "remove_whatsapp_only_numbers"


def _remove(user, *people):
    return run_tool(user, TOOL, people=list(people))["results"]


@pytest.mark.django_db
class TestRemoveFromWhatsapp:
    def test_needs_manage_users(self, manage_users_user):
        assert TOOL not in tool_names(make_user())
        assert TOOL in tool_names(manage_users_user)

    def test_removes_by_phone_and_audits_actor_without_the_number(self, manage_users_user):
        WhatsAppGroupNumber.objects.create(phone_number="+12025550123", name="Pat")

        [res] = _remove(manage_users_user, "(202) 555-0123")

        assert res["result"] == "removed"
        assert not WhatsAppGroupNumber.objects.exists()
        entry = AuditLogEntry.objects.get(action="whatsapp_group_number_removed")
        assert entry.actor_id == manage_users_user.pk
        assert "+1202" not in str(entry.details) + entry.target_id

    def test_removes_by_name_and_reports_per_person(self, manage_users_user):
        WhatsAppGroupNumber.objects.create(phone_number="+12025550124", name="Pat Doe")

        results = _remove(manage_users_user, "pat doe", "Nobody Here")

        assert [r["result"] for r in results] == ["removed", "not_found"]

    def test_ambiguous_name_changes_nothing(self, manage_users_user):
        for n in ("+12025550125", "+12025550126"):
            WhatsAppGroupNumber.objects.create(phone_number=n, name="Alex")

        [res] = _remove(manage_users_user, "Alex")

        assert res["result"] == "ambiguous"
        assert len(res["candidates"]) == 2
        assert "+1202" not in str(res)
        assert WhatsAppGroupNumber.objects.count() == 2
