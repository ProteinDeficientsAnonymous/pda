import pytest
from community.models import WhatsAppGroupNumber
from django.core.management import call_command
from users.models import User

HEADER = "name,phone,site_account,member_id,in_whatsapp,site_pause,whatsapp_removal,paused_on,wa_removed_on,notes\n"


@pytest.fixture
def csv_file(tmp_path):
    path = tmp_path / "removal.csv"
    path.write_text(
        HEADER
        + "A,+12025550101,yes,,yes,needed,needed,,2026-12-06,\n"
        + "B,+12025550102,yes,,yes,needed,n/a,,,\n"
        + "C,+12025550103,no,,yes,n/a (no account),needed,,2026-12-06,\n"
        + "D,+12025550104,yes,,yes,needed,needed,,2026-12-06,\n"
    )
    return path


def _setup():
    for phone in ("+12025550101", "+12025550102"):
        User.objects.create_user(phone_number=phone, password="x", has_joined_whatsapp=True)
    WhatsAppGroupNumber.objects.create(phone_number="+12025550103")


@pytest.mark.django_db
def test_dry_run_changes_nothing_and_prints_counts_only(csv_file, capsys):
    _setup()
    call_command("sync_whatsapp_removals", csv_file, "--dry-run")
    out = capsys.readouterr().out
    assert "users_to_clear=1 users_already_clear=0 users_not_found=1" in out
    assert "+1202" not in out
    assert User.objects.filter(has_joined_whatsapp=True).count() == 2
    assert WhatsAppGroupNumber.objects.count() == 1


@pytest.mark.django_db
def test_applies_and_is_idempotent(csv_file, capsys):
    _setup()
    call_command("sync_whatsapp_removals", csv_file)
    call_command("sync_whatsapp_removals", csv_file)
    assert not User.objects.get(phone_number="+12025550101").has_joined_whatsapp
    assert User.objects.get(phone_number="+12025550102").has_joined_whatsapp
    assert WhatsAppGroupNumber.objects.count() == 0
    assert "users_to_clear=0" in capsys.readouterr().out
