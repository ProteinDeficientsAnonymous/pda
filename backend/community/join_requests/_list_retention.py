from datetime import timedelta

from django.db.models import Q, QuerySet
from django.utils import timezone
from users.models import User

from community.join_requests._history import PhoneLookups
from community.join_requests.grace import WHATSAPP_GRACE_DAYS
from community.models import JoinRequest, JoinRequestStatus

ADMITTED_STATUSES = (JoinRequestStatus.APPROVED, JoinRequestStatus.TENTATIVE)


def aged_out_phones() -> QuerySet:
    """Phones whose approved or tentative rows no longer need a vetter's eye."""
    cutoff = timezone.now() - timedelta(days=WHATSAPP_GRACE_DAYS)
    # Legacy users onboarded before onboarded_at existed have it as null;
    # treat them as past the grace window.
    past_grace = Q(
        Q(onboarded_at__lt=cutoff) | Q(onboarded_at__isnull=True),
        needs_onboarding=False,
        has_joined_whatsapp=True,
    )
    # Archived people can't sign in to onboard, so their rows would never age out.
    archived = Q(archived_at__isnull=False)
    return User.objects.filter(past_grace | archived).values_list("phone_number", flat=True)


def superseded_by_pause(jr: JoinRequest, lookups: PhoneLookups) -> bool:
    """A pause clears has_joined_whatsapp, so rows decided before it would otherwise reappear."""
    user = lookups.users_by_phone.get(jr.phone_number)
    if user is None or jr.status not in ADMITTED_STATUSES:
        return False
    decided_at = jr.status_changed_at or jr.submitted_at
    stamps = (user.attendance_paused_at, user.restored_at)
    return any(stamp is not None and stamp > decided_at for stamp in stamps)
