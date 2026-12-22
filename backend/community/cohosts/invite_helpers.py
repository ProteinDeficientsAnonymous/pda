"""Co-host invite helpers — diffing user input against existing invites,
plus lazy-on-read expiration of pending invites past the event end.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from notifications.cohost_notifications import create_cohost_invite_notifications
from notifications.email_helpers import CohostInviteEmailDetails, send_cohost_invite_email
from notifications.email_sender import get_email_sender
from notifications.service import broadcast_cohost_change
from users.helpers import visible_display_name
from users.models import MembershipStatus, User

from community.models import CoHostInviteStatus, Event, EventCoHostInvite
from community.validation import Code, raise_validation

if TYPE_CHECKING:
    from collections.abc import Iterable

    from users.models import User as UserModel

logger = logging.getLogger("pda.community.cohost_invite_helpers")


_EXPIRED_FLAG = "_stale_cohost_invites_expired"


def expire_stale_cohost_invites(event: Event) -> None:
    """Expire a past event's PENDING invites so no read shows them; once per loaded instance."""
    if not event.is_past or getattr(event, _EXPIRED_FLAG, False):
        return
    EventCoHostInvite.objects.filter(event=event, status=CoHostInviteStatus.PENDING).update(
        status=CoHostInviteStatus.EXPIRED, decided_at=timezone.now()
    )
    setattr(event, _EXPIRED_FLAG, True)


_ACTIVE_OR_PENDING = (CoHostInviteStatus.PENDING, CoHostInviteStatus.ACCEPTED)


def _upsert_pending_invite(
    event: Event,
    user_id: str,
    inviter: UserModel,
    existing: EventCoHostInvite | None,
) -> bool:
    """Create or flip a row to PENDING for ``user_id``. Returns True if newly invited."""
    if existing is None:
        EventCoHostInvite.objects.create(
            event=event,
            user_id=user_id,
            invited_by=inviter,
            status=CoHostInviteStatus.PENDING,
        )
        return True
    if existing.status in _ACTIVE_OR_PENDING:
        return False
    existing.status = CoHostInviteStatus.PENDING
    existing.invited_by = inviter
    existing.decided_at = None
    existing.save(update_fields=["status", "invited_by", "decided_at"])
    return True


def _rescind_invite(invite: EventCoHostInvite) -> bool:
    """Flip a PENDING/ACCEPTED invite to RESCINDED. Returns True if it was ACCEPTED
    (so the caller knows to remove the user from ``event.co_hosts``)."""
    if invite.status not in _ACTIVE_OR_PENDING:
        return False
    was_accepted = invite.status == CoHostInviteStatus.ACCEPTED
    invite.status = CoHostInviteStatus.RESCINDED
    invite.decided_at = timezone.now()
    invite.save(update_fields=["status", "decided_at"])
    return was_accepted


def rescind_pending_cohost_invite(event: Event, user_id) -> bool:
    """Rescind the user's PENDING invite; accepted co-hosts are left for the hosts to manage."""
    invite = EventCoHostInvite.objects.filter(
        event=event, user_id=user_id, status=CoHostInviteStatus.PENDING
    ).first()
    if invite is None:
        return False
    _rescind_invite(invite)
    return True


def diff_cohost_invites(
    event: Event,
    co_host_ids: Iterable[str],
    inviter: UserModel,
) -> tuple[list[str], list[str]]:
    """Reconcile event.co_hosts + cohost_invites against the requested co-host id list.

    For each requested id:
      - no existing invite → create PENDING
      - existing PENDING / ACCEPTED → noop
      - existing DECLINED / RESCINDED / EXPIRED → flip to PENDING
        (clear decided_at; treat as a fresh invite)

    For ids removed from the list:
      - PENDING → flip to RESCINDED
      - ACCEPTED → flip to RESCINDED AND remove from event.co_hosts

    Returns ``(newly_invited_user_ids, ids_removed_from_event_co_hosts)`` so the
    caller can fire notifications and trigger live-update broadcasts.

    `event.co_hosts` continues to mean "users who have an ACCEPTED invite". It
    is not touched directly except to remove a user when their accepted invite
    is rescinded by the inviter.

    The event creator is silently filtered out of the requested ids — they're
    already a host and don't need a co-host invite for their own event.

    Raises ``Code.CoHostInvite.EVENT_IS_PAST`` if the input would create or
    revive a pending invite on a past event. Removals continue to work — the
    host can still trim the roster after the fact.

    Raises ``Code.CoHostInvite.NOT_MEMBER`` if the input would create or revive
    an invite for a non-member — only members can host.
    """
    next_ids = _next_ids_excluding_creator(event, co_host_ids)
    existing_by_user = {str(inv.user_id): inv for inv in event.cohost_invites.all()}
    _check_past_event_guard(event, next_ids, existing_by_user)
    _check_members_only_guard(next_ids, existing_by_user)

    newly_invited: list[str] = []
    accepted_co_host_ids_to_remove: list[str] = []

    with transaction.atomic():
        for user_id in next_ids:
            if _upsert_pending_invite(event, user_id, inviter, existing_by_user.get(user_id)):
                newly_invited.append(user_id)
        for user_id, invite in existing_by_user.items():
            if user_id in next_ids:
                continue
            if _rescind_invite(invite):
                accepted_co_host_ids_to_remove.append(user_id)
        if accepted_co_host_ids_to_remove:
            event.co_hosts.remove(*accepted_co_host_ids_to_remove)

    return newly_invited, accepted_co_host_ids_to_remove


def add_cohost_invites(
    event: Event,
    co_host_ids: Iterable[str],
    inviter: UserModel,
) -> list[str]:
    """Invite the given users without touching anyone already on the event.

    Set-union counterpart to ``diff_cohost_invites``: ids absent from the input
    are left alone rather than rescinded, so a caller can add a co-host without
    first knowing the full current roster.

    Returns the newly-invited user ids so the caller can fire notifications.
    """
    next_ids = _next_ids_excluding_creator(event, co_host_ids)
    existing_by_user = {str(inv.user_id): inv for inv in event.cohost_invites.all()}
    _check_past_event_guard(event, next_ids, existing_by_user)
    _check_members_only_guard(next_ids, existing_by_user)

    newly_invited: list[str] = []
    with transaction.atomic():
        for user_id in next_ids:
            if _upsert_pending_invite(event, user_id, inviter, existing_by_user.get(user_id)):
                newly_invited.append(user_id)
    return newly_invited


def invite_cohosts_and_notify(
    event: Event,
    co_host_ids: Iterable[str],
    inviter: UserModel,
) -> list[str]:
    """Invite with set-union semantics, then notify, email and live-ping the newly invited."""
    newly_invited = add_cohost_invites(event, co_host_ids, inviter)
    if newly_invited:
        create_cohost_invite_notifications(event, newly_invited, inviter)
        send_cohost_invite_emails(event, newly_invited, inviter)
        broadcast_cohost_change(
            event,
            exclude_user_ids={str(inviter.pk)},
            extra_user_ids=set(newly_invited),
        )
    return newly_invited


def _next_ids_excluding_creator(event: Event, co_host_ids: Iterable[str]) -> set[str]:
    """Normalize requested ids, dropping the creator only while they're still a
    host — once they step down they're re-invitable like anyone else."""
    next_ids = {str(uid) for uid in co_host_ids}
    creator_id = event.created_by_id
    if creator_id is not None and event.co_hosts.filter(pk=creator_id).exists():
        next_ids.discard(str(creator_id))
    return next_ids


def _check_past_event_guard(
    event: Event,
    next_ids: set[str],
    existing_by_user: dict[str, EventCoHostInvite],
) -> None:
    """Raise EVENT_IS_PAST if any requested id would create or revive an invite.

    Mirrors the logic in ``_upsert_pending_invite`` — a request is "upsert-y"
    if there's no existing row, or there is one but it's in a non-active state
    (declined / rescinded / expired / removed) that would get flipped back to
    pending. Removals are unaffected; the guard is a no-op for those.
    """
    if event.is_past and _ids_to_upsert(next_ids, existing_by_user):
        raise_validation(Code.CoHostInvite.EVENT_IS_PAST, status_code=400)


def _check_members_only_guard(
    next_ids: set[str],
    existing_by_user: dict[str, EventCoHostInvite],
) -> None:
    """Raise NOT_MEMBER if any id that would be newly invited or revived is a non-member."""
    reject_non_member_cohosts(_ids_to_upsert(next_ids, existing_by_user))


def reject_non_member_cohosts(user_ids: Iterable[str]) -> None:
    """Raise NOT_MEMBER if any of ``user_ids`` is not a member (e.g. a tentative member)."""
    ids = list(user_ids)
    if (
        ids
        and User.objects.filter(pk__in=ids)
        .exclude(membership_status=MembershipStatus.ACTIVE_MEMBER)
        .exists()
    ):
        raise_validation(Code.CoHostInvite.NOT_MEMBER, status_code=400)


def _ids_to_upsert(next_ids: set[str], existing_by_user: dict[str, EventCoHostInvite]) -> list[str]:
    return [
        user_id
        for user_id in next_ids
        if (existing := existing_by_user.get(user_id)) is None
        or existing.status not in _ACTIVE_OR_PENDING
    ]


def send_cohost_invite_emails(
    event: Event,
    new_user_ids: Iterable[str],
    inviter: UserModel,
) -> None:
    """Email newly-invited co-hosts, complementing the in-app notification.

    Legacy users may have no email on file — skip silently rather than crash
    the invite flow. One bad send must not block the others.
    """
    inviter_id = str(inviter.pk)
    invited_by_name = visible_display_name(inviter, None)
    recipients = User.objects.filter(pk__in=[uid for uid in new_user_ids if str(uid) != inviter_id])
    sender = get_email_sender()
    event_url = f"{settings.FRONTEND_BASE_URL}/events/{event.slug or event.pk}"
    for user in recipients:
        if not user.email:
            continue
        try:
            result = send_cohost_invite_email(
                sender=sender,
                details=CohostInviteEmailDetails(
                    to=user.email,
                    display_name=user.full_name or "",
                    inviter_name=invited_by_name,
                    event_title=event.title,
                    event_url=event_url,
                ),
            )
        except Exception:
            logger.warning("cohost_invite_email_send_exception", exc_info=True)
            continue
        if not result.success:
            logger.warning("cohost_invite_email_failed", extra={"error": result.error})


def get_pending_invites_for_event(event: Event) -> list[EventCoHostInvite]:
    """Return the event's pending invites after running lazy expiration.

    Caller must have already verified the viewer is allowed to see them.
    """
    expire_stale_cohost_invites(event)
    return list(
        EventCoHostInvite.objects.filter(
            event=event, status=CoHostInviteStatus.PENDING
        ).select_related("user")
    )


def get_my_pending_invite(event: Event, user) -> EventCoHostInvite | None:
    """Return the requesting user's PENDING invite for this event, or None."""
    if user is None or user.is_archived:
        return None
    expire_stale_cohost_invites(event)
    return EventCoHostInvite.objects.filter(
        event=event, user=user, status=CoHostInviteStatus.PENDING
    ).first()


def has_pending_cohost_invite(event: Event, user) -> bool:
    """Cheap EXISTS check used by the draft visibility gate.

    Without this, a pending cohost invitee would 404 on the draft they were
    invited to and never get to the accept/decline banner.
    """
    if user is None or user.is_archived:
        return False
    expire_stale_cohost_invites(event)
    return EventCoHostInvite.objects.filter(
        event=event, user=user, status=CoHostInviteStatus.PENDING
    ).exists()
