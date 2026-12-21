import logging

from config.audit import AuditTarget, AuditTargetType, audit_log
from django.conf import settings
from django.db.models import F, Q
from notifications.email_helpers import (
    RsvpEmailDetails,
    format_event_when,
)
from pydantic import BaseModel
from users.models import MembershipStatus, User

from community.events.schemas import EventOut
from community.models import Event, EventRSVP, JoinRequest
from community.rsvps.payment import payment_enforced_for_event
from community.shared import logger
from community.validation import Code, raise_validation


class PublicRsvpStateOut(BaseModel):
    status: str
    has_plus_one: bool


class PublicRsvpOut(BaseModel):
    event: EventOut
    rsvp: PublicRsvpStateOut
    rsvp_token: str


def load_public_rsvp_event(event_id, *, for_update: bool = False) -> Event:
    """Fetch a public-RSVP event: 404 if it can't be seen at all, else 400 with the
    specific reason if it's visible but closed — mirrors _validate_rsvp_access."""
    qs = Event.objects.prefetch_related("co_hosts")
    if for_update:
        qs = qs.select_for_update()
    event = qs.filter(id=event_id).first()
    if event is None or not event.is_public_rsvp_visible:
        raise_validation(Code.Event.NOT_FOUND, status_code=404)
    if not event.rsvp_enabled:
        raise_validation(Code.Event.RSVPS_NOT_ENABLED, status_code=400)
    if event.is_cancelled:
        raise_validation(Code.Event.RSVPS_CLOSED_CANCELLED, status_code=400)
    if event.is_past:
        raise_validation(Code.Event.RSVPS_CLOSED_PAST, status_code=400)
    return event


def reject_if_rejected_applicant(request, phone_number: str, event_id) -> None:
    """A rejected applicant re-applies before rsvping; the code is generic so the form can't probe for a rejection."""
    if not JoinRequest.latest_is_rejected(phone_number):
        return
    audit_log(
        logging.WARNING,
        "public_rsvp_rejected_applicant_blocked",
        request,
        target=AuditTarget(type=AuditTargetType.EVENT, id=str(event_id)),
    )
    raise_validation(Code.Event.RSVP_COULD_NOT_BE_CREATED, status_code=409)


def collect_event_links(event: Event) -> list[str]:
    return [link for link in (event.whatsapp_link, event.partiful_link, event.other_link) if link]


def remindable_rsvp_q() -> Q:
    """RSVPs whose guest gets reminder emails; an archived guest only for ones made since archiving."""
    paused = Q(user__membership_status=MembershipStatus.GUIDELINES_PAUSED) | Q(
        user__status_before_archive=MembershipStatus.GUIDELINES_PAUSED
    )
    # Older ones survive on cancelled events, which can be uncancelled.
    current = Q(user__archived_at__isnull=True) | Q(status_changed_at__gte=F("user__archived_at"))
    return Q(user__is_active=True, user__email__gt="") & current & ~paused


def manage_rsvp_url(token: str) -> str:
    return f"{settings.FRONTEND_BASE_URL}/my-rsvps?token={token}"


def event_page_url(event: Event) -> str:
    return f"{settings.FRONTEND_BASE_URL}/events/{event.slug or event.id}"


def email_details(event: Event, user: User, token_str: str) -> RsvpEmailDetails:
    return RsvpEmailDetails(
        to=user.email,
        display_name=user.first_name,
        event_title=event.title,
        event_when=format_event_when(event),
        event_location=event.location,
        event_links=collect_event_links(event),
        manage_url=manage_rsvp_url(token_str),
        join_url=f"{settings.FRONTEND_BASE_URL}/join",
    )


def log_email_failure(request, event: Event, user: User, exc: Exception) -> None:
    logger.warning("public rsvp email failed", exc_info=True)
    audit_log(
        logging.WARNING,
        "public_rsvp_email_failed",
        request,
        target=AuditTarget(
            type=AuditTargetType.EVENT,
            id=str(event.id),
            details={"user_id": str(user.pk), "error": str(exc)},
        ),
    )


def unpaid_user_ids(event: Event, user_ids: list[str]) -> set:
    """Of user_ids, those whose rsvp lacks a standing payment confirmation.

    Empty when the event needs no payment. A confirmed rsvp can land on the
    waitlist at capacity and keep its stamp, so promotion is not proof of debt.
    """
    if not payment_enforced_for_event(event):
        return set()
    paid = EventRSVP.objects.filter(
        event=event,
        user_id__in=user_ids,
        paid_confirmed_at__isnull=False,
    ).values_list("user_id", flat=True)
    return {str(uid) for uid in user_ids} - {str(uid) for uid in paid}
