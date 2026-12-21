import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from users.models import User
from users.phone import normalize_phone_number

from community.models import WhatsAppGroupNumber


class Command(BaseCommand):
    help = (
        "Apply a whatsapp removal csv: clear has_joined_whatsapp for site accounts removed "
        "from the group and drop no-account numbers from the group table (idempotent)."
    )

    def add_arguments(self, parser):
        parser.add_argument("csv_path", type=Path)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, csv_path: Path, dry_run: bool, **options):
        if not csv_path.is_file():
            raise CommandError("csv file not found")
        with csv_path.open(newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        removed_with_account = {
            normalize_phone_number(r["phone"].strip())
            for r in rows
            if r["site_account"].strip() == "yes" and r["wa_removed_on"].strip()
        }
        no_account = {
            normalize_phone_number(r["phone"].strip())
            for r in rows
            if r["site_account"].strip() == "no"
        }
        matched = User.objects.filter(phone_number__in=removed_with_account)
        users = matched.filter(has_joined_whatsapp=True)
        table_rows = WhatsAppGroupNumber.objects.filter(phone_number__in=no_account)
        matched_count, to_clear = matched.count(), users.count()
        counts = {
            "rows": len(rows),
            "users_to_clear": to_clear,
            "users_already_clear": matched_count - to_clear,
            "users_not_found": len(removed_with_account) - matched_count,
            "table_rows_to_delete": table_rows.count(),
        }
        if not dry_run:
            with transaction.atomic():
                users.update(has_joined_whatsapp=False)
                table_rows.delete()
        prefix = "dry run: " if dry_run else ""
        self.stdout.write(prefix + " ".join(f"{k}={v}" for k, v in counts.items()))
