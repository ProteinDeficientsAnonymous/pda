from collections.abc import Iterable

from community.models import Event, EventRSVP, RSVPStatus
from community.rsvps.answers import has_priced_question, order_total_cents


def event_requires_payment_confirmation(event: Event) -> bool:
    has_payment_method = event.accept_paypal or any(
        bool(value.strip()) for value in (event.venmo_link, event.cashapp_link, event.zelle_info)
    )
    if not has_payment_method:
        return False
    return bool(event.price) or bool(event.price_note.strip()) or has_priced_question(event)


def can_see_payment_details(event: Event, is_authed: bool) -> bool:
    return is_authed or (
        event.is_public_rsvp_eligible and event_requires_payment_confirmation(event)
    )


def payment_enforced_for_event(event: Event) -> bool:
    return event_requires_payment_confirmation(event)


def _owes_nothing(event: Event, responses: dict) -> bool:
    return order_total_cents(event, responses) == 0


def unpaid_rsvps(event: Event, rsvps: Iterable[EventRSVP]) -> list[EventRSVP]:
    """Those still owing: no payment confirmation, and not an order that came to $0."""
    if not payment_enforced_for_event(event):
        return []
    return [
        r
        for r in rsvps
        if r.paid_confirmed_at is None and not _owes_nothing(event, r.questionnaire_responses or {})
    ]


def requires_payment_gate(
    event: Event, existing: EventRSVP | None, final_status: str, responses: dict | None = None
) -> bool:
    """param(responses): the answers snapshot being saved."""
    if final_status != RSVPStatus.ATTENDING:
        return False
    if not payment_enforced_for_event(event) or _owes_nothing(event, responses or {}):
        return False
    return existing is None or existing.paid_confirmed_at is None
