import pytest
from community.models import WhatsAppGroupNumber
from django.core.management import call_command
from users.models import User


@pytest.fixture
def csv_file(tmp_path):
    path = tmp_path / "numbers.csv"
    path.write_text(
        "name,phone\nAda,+12025550101\n,(202) 555-0102\nHas Account,+12025550103\nNo Phone,\nShort Row\nBad Number,12345\n"
    )
    return path


@pytest.mark.django_db
def test_loads_normalized_numbers_and_skips_accounts(csv_file, capsys):
    User.objects.create_user(phone_number="+12025550103", password="x")
    call_command("load_whatsapp_group_numbers", csv_file)
    assert set(WhatsAppGroupNumber.objects.values_list("phone_number", flat=True)) == {
        "+12025550101",
        "+12025550102",
    }
    out = capsys.readouterr().out
    assert "created=2" in out
    assert "skipped_invalid=1" in out


@pytest.mark.django_db
def test_idempotent_and_dry_run_writes_nothing(csv_file):
    call_command("load_whatsapp_group_numbers", csv_file, "--dry-run")
    assert WhatsAppGroupNumber.objects.count() == 0
    call_command("load_whatsapp_group_numbers", csv_file)
    call_command("load_whatsapp_group_numbers", csv_file)
    assert WhatsAppGroupNumber.objects.count() == 3
