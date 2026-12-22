from collections import defaultdict
from datetime import datetime
from typing import NamedTuple

from django.db.models import Prefetch, Q
from pydantic import BaseModel
from users.models import PAUSED_STATUSES, MembershipStatus, User

from community.join_requests.whatsapp import whatsapp_group_phones
from community.models import EventRSVP, JoinRequest, JoinRequestStatus


class PreviousRejectionOut(BaseModel):
    status_changed_at: datetime | None = None
    status_changed_by_name: str | None = None
    rejection_reason: str = ""
    rejection_note: str = ""


class PreviousArchiveOut(BaseModel):
    archived_at: datetime | None = None
    archived_by_name: str | None = None
    paused_status: MembershipStatus | None = None


class PhoneLookups(NamedTuple):
    users_by_phone: dict[str, User]
    archived_by_email: dict[str, User]
    rejections_by_phone: dict[str, list[JoinRequest]]
    whatsapp_phones: set[str]


def phone_lookups(join_requests: list[JoinRequest]) -> PhoneLookups:
    """Users (with rsvps) and rejected requests, newest first, for every phone in the batch.

    Also the archived accounts holding any of the batch's emails.
    """
    phones = {jr.phone_number for jr in join_requests}
    emails = {jr.email for jr in join_requests if jr.email}
    users = list(
        User.objects.filter(
            Q(phone_number__in=phones) | Q(email__in=emails, archived_at__isnull=False)
        )
        .select_related("membership_status_changed_by")
        .prefetch_related(
            Prefetch("event_rsvps", queryset=EventRSVP.objects.select_related("event"))
        )
    )
    rejected = (
        JoinRequest.objects.filter(phone_number__in=phones, status=JoinRequestStatus.REJECTED)
        .select_related("status_changed_by")
        .order_by("-submitted_at")
    )
    rejections: dict[str, list[JoinRequest]] = defaultdict(list)
    for rejection in rejected:
        rejections[rejection.phone_number].append(rejection)
    return PhoneLookups(
        users_by_phone={u.phone_number: u for u in users},
        archived_by_email={u.email: u for u in users if u.email and u.archived_at is not None},
        rejections_by_phone=rejections,
        whatsapp_phones=whatsapp_group_phones(phones),
    )


class PhoneHistory(NamedTuple):
    phone_user: User | None
    previous_archive: PreviousArchiveOut | None
    email_archive: PreviousArchiveOut | None
    previous_rejection: JoinRequest | None


def previous_archive_out(user: User | None) -> PreviousArchiveOut | None:
    """While archived, the last status change is the archive itself."""
    if user is None or user.archived_at is None:
        return None
    by = user.membership_status_changed_by
    before = user.status_before_archive
    return PreviousArchiveOut(
        archived_at=user.archived_at,
        archived_by_name=by.full_name if by else None,
        paused_status=MembershipStatus(before) if before in PAUSED_STATUSES else None,
    )


def phone_history(jr: JoinRequest, lookups: PhoneLookups) -> PhoneHistory:
    phone_user = lookups.users_by_phone.get(jr.phone_number)
    email_user = lookups.archived_by_email.get(jr.email)
    rejections = lookups.rejections_by_phone.get(jr.phone_number, [])
    return PhoneHistory(
        phone_user=phone_user,
        previous_archive=previous_archive_out(phone_user),
        email_archive=None if email_user == phone_user else previous_archive_out(email_user),
        previous_rejection=next((r for r in rejections if r.submitted_at < jr.submitted_at), None),
    )


def previous_rejection_out(rejection: JoinRequest | None) -> PreviousRejectionOut | None:
    if rejection is None:
        return None
    by = rejection.status_changed_by
    return PreviousRejectionOut(
        status_changed_at=rejection.status_changed_at,
        status_changed_by_name=by.full_name if by else None,
        rejection_reason=rejection.rejection_reason,
        rejection_note=rejection.rejection_note,
    )
