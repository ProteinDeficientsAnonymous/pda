from datetime import UTC, date, datetime
from decimal import Decimal

from community.models import ReserveEntry, ReserveEntryKind

_UPDATED_AT = datetime(2026, 6, 1, 18, 0, tzinfo=UTC)
_ENTRIES = (
    ("12/14 holiday potluck", ReserveEntryKind.EVENT, date(2025, 12, 14), "300.00", "280.00"),
    ("4/25 donut walk", ReserveEntryKind.EVENT, date(2026, 4, 25), "350.00", "265.47"),
    ("5/9 spicy moon brunch", ReserveEntryKind.EVENT, date(2026, 5, 9), "1440.00", "1479.64"),
    ("name tags", ReserveEntryKind.COST, date(2026, 5, 20), "0.00", "18.99"),
)


def seed_reserve() -> None:
    ReserveEntry.objects.filter(label__in=[e[0] for e in _ENTRIES]).delete()
    for label, kind, occurred_on, collected, paid_out in _ENTRIES:
        ReserveEntry.objects.create(
            label=label,
            kind=kind,
            occurred_on=occurred_on,
            collected=Decimal(collected),
            paid_out=Decimal(paid_out),
        )
    ReserveEntry.objects.filter(label__in=[e[0] for e in _ENTRIES]).update(updated_at=_UPDATED_AT)
