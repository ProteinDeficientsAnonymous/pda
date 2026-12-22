import csv
import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from users.models import User
from users.phone import normalize_phone_number

from community.models import WhatsAppGroupNumber

E164 = re.compile(r"\+[1-9]\d{6,14}")


class Command(BaseCommand):
    help = "Load WhatsApp-group numbers with no site account from a name,phone CSV (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", type=Path)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, csv_path: Path, dry_run: bool, **options):
        if not csv_path.is_file():
            raise CommandError("csv file not found")
        with csv_path.open(newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        normalized = {
            normalize_phone_number(phone): (r.get("name") or "").strip()[:150]
            for r in rows
            if (phone := (r.get("phone") or "").strip())
        }
        phones = {p: n for p, n in normalized.items() if E164.fullmatch(p)}
        has_account = set(
            User.objects.filter(phone_number__in=phones).values_list("phone_number", flat=True)
        )
        existing = set(
            WhatsAppGroupNumber.objects.filter(phone_number__in=phones).values_list(
                "phone_number", flat=True
            )
        )
        new = [p for p in phones if p not in existing and p not in has_account]
        if not dry_run:
            WhatsAppGroupNumber.objects.bulk_create(
                [WhatsAppGroupNumber(phone_number=p, name=phones[p]) for p in new]
            )
        prefix = "dry run: " if dry_run else ""
        self.stdout.write(
            f"{prefix}rows={len(rows)} created={len(new)} "
            f"already_loaded={len(existing)} skipped_has_account={len(has_account - existing)} "
            f"skipped_invalid={len(normalized) - len(phones)}"
        )
