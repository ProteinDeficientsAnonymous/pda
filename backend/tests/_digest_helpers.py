from datetime import datetime, timedelta

from community.models import Event, EventType, JoinRequest, JoinRequestStatus
from django.utils import timezone
from users.models import MembershipStatus, User

# On the 1st the weekly digest only goes to monthly opt-outs, so pin tests to mid-month.
NOT_THE_FIRST = datetime(2026, 6, 10, 16, 0, 0)


def freeze_digest(monkeypatch, when: datetime = NOT_THE_FIRST) -> None:
    frozen = timezone.make_aware(when)
    monkeypatch.setattr(
        "community.management.commands.send_weekly_digest.timezone.now",
        lambda: frozen,
    )
    monkeypatch.setattr("django.utils.timezone.now", lambda: frozen)


def make_tentative(phone_number: str, **extra) -> User:
    user = User.objects.create(
        phone_number=phone_number,
        email=f"{phone_number}@example.test",
        first_name="Sprout",
        membership_status=MembershipStatus.TENTATIVE,
        **extra,
    )
    JoinRequest.objects.create(
        first_name="Sprout",
        phone_number=phone_number,
        email=user.email,
        user=user,
        status=JoinRequestStatus.TENTATIVE,
    )
    return user


def make_event(title: str = "Vegan Potluck", days_out: float = 5, **extra) -> Event:
    extra.setdefault("event_type", EventType.OFFICIAL)
    return Event.objects.create(
        title=title,
        start_datetime=timezone.now() + timedelta(days=days_out),
        location="the park",
        **extra,
    )
