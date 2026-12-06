import pytest
from audit.models import AuditLogEntry
from community.models import WhatsAppGroupNumber

from tests._mcp_tool_helpers import run_tool, tool_names
from tests._users import make_user

REMOVE, ADD = "remove_from_whatsapp", "add_to_whatsapp_group"


def _remove(user, *people):
    return run_tool(user, REMOVE, people=list(people))["results"]


@pytest.mark.django_db
class TestPermissions:
    def test_hidden_without_manage_users(self):
        assert not {REMOVE, ADD} & tool_names(make_user())

    def test_listed_with_manage_users(self, manage_users_user):
        assert {REMOVE, ADD} <= tool_names(manage_users_user)


@pytest.mark.django_db
class TestRemove:
    def test_deletes_row_by_phone_and_audits_actor(self, manage_users_user):
        WhatsAppGroupNumber.objects.create(phone_number="+12025550123", name="Pat")

        [res] = _remove(manage_users_user, "(202) 555-0123")

        assert res["result"] == "removed_from_table"
        assert not WhatsAppGroupNumber.objects.exists()
        entry = AuditLogEntry.objects.get(action="whatsapp_group_number_removed")
        assert entry.actor_id == manage_users_user.pk
        assert "+1202" not in str(entry.details)

    def test_clears_member_flag_by_name(self, manage_users_user):
        member = make_user(first_name="Sam", last_name="Lee", has_joined_whatsapp=True)

        [res] = _remove(manage_users_user, "sam lee")

        assert res["result"] == "cleared_member_flag"
        member.refresh_from_db()
        assert member.has_joined_whatsapp is False
        assert AuditLogEntry.objects.filter(action="user_updated").exists()

    def test_member_not_tracked(self, manage_users_user):
        make_user(first_name="Sam", last_name="Lee")
        assert _remove(manage_users_user, "Sam Lee")[0]["result"] == "already_not_tracked"

    def test_not_found(self, manage_users_user):
        assert _remove(manage_users_user, "Nobody Here")[0]["result"] == "not_found"

    def test_ambiguous_name_changes_nothing_and_hides_phones(self, manage_users_user):
        WhatsAppGroupNumber.objects.create(phone_number="+12025550124", name="Alex")
        make_user(first_name="Alex", has_joined_whatsapp=True)

        [res] = _remove(manage_users_user, "Alex")

        assert res["result"] == "ambiguous"
        assert {c["kind"] for c in res["candidates"]} == {"table_row", "member"}
        assert "+1202" not in str(res)
        assert WhatsAppGroupNumber.objects.count() == 1

    def test_candidate_id_resolves(self, manage_users_user):
        row = WhatsAppGroupNumber.objects.create(phone_number="+12025550125", name="Alex")
        assert _remove(manage_users_user, str(row.pk))[0]["result"] == "removed_from_table"

    def test_several_people_get_per_person_results(self, manage_users_user):
        WhatsAppGroupNumber.objects.create(phone_number="+12025550126")
        results = _remove(manage_users_user, "+12025550126", "Ghost")
        assert [r["result"] for r in results] == ["removed_from_table", "not_found"]


@pytest.mark.django_db
class TestAdd:
    def test_adds_and_audits(self, manage_users_user):
        res = run_tool(manage_users_user, ADD, phone="2025550130", name="Kai")

        assert res["result"] == "added"
        assert WhatsAppGroupNumber.objects.get(phone_number="+12025550130").name == "Kai"
        entry = AuditLogEntry.objects.get(action="whatsapp_group_number_added")
        assert entry.actor_id == manage_users_user.pk

    def test_already_loaded(self, manage_users_user):
        WhatsAppGroupNumber.objects.create(phone_number="+12025550131")
        assert run_tool(manage_users_user, ADD, phone="+12025550131")["result"] == "already_loaded"

    def test_member_number_skipped(self, manage_users_user):
        make_user(phone_number="+12025550132")
        res = run_tool(manage_users_user, ADD, phone="+12025550132")
        assert res["result"] == "is_member"
        assert not WhatsAppGroupNumber.objects.exists()

    def test_invalid_number_rejected(self, manage_users_user):
        assert run_tool(manage_users_user, ADD, phone="abc")["result"] == "invalid_number"
        assert not WhatsAppGroupNumber.objects.exists()
