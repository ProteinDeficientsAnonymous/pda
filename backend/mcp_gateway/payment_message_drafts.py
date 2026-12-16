from datetime import datetime
from typing import Any

from community.cashapp.import_types import GapGuest
from django.conf import settings

CASHAPP_HANDLE = "$pdanyc"

NO_PAYMENT_TEXT = (
    "hi {name}! i'm going through payments for {event} and i don't see a cash app payment "
    "that matches you yet. could you send the name on your cash app account (or a screenshot "
    "of the payment)? it may have come through under a different name. if you haven't paid "
    "yet, it's {price} to {handle}. thanks!"
)

PAID_NOT_RSVPD_TEXT = (
    "hi {name}! i got your {price} payment for {event}, thank you! it looks like you didn't "
    "get a chance to go back to the website to finish rsvping after you paid. you can rsvp "
    "here: {url}. when you get to the payment step, just say you've already paid and i'll "
    "match it up. see you there!"
)


def _event_phrase(title: str, start: datetime | None) -> str:
    if start is None:
        return title.lower()
    local = start.astimezone(settings.COMMUNITY_TZ)
    return f"{title.lower()} on {local.strftime('%b')} {local.day}".lower()


def _first_name(name: str) -> str:
    return (name.split() or [name])[0].lower()


def message_drafts(
    event: dict[str, Any],
    start: datetime | None,
    gap_guests: list[GapGuest],
    unplaced: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Ready-to-send texts for guests with no payment found and payers who never rsvped."""
    phrase = _event_phrase(event["title"], start)
    price = f"${event['price']}"
    drafts: list[dict[str, Any]] = []
    for g in gap_guests:
        if g.pending_payment_ids:
            continue
        text = NO_PAYMENT_TEXT.format(
            name=_first_name(g.name), event=phrase, price=price, handle=CASHAPP_HANDLE
        )
        drafts.append(
            {"kind": "no_payment_found", "user_id": g.user_id, "to": g.name, "text": text}
        )
    for p in unplaced:
        text = PAID_NOT_RSVPD_TEXT.format(
            name=_first_name(p["sender"]), event=phrase, price=price, url=event["url"]
        )
        drafts.append(
            {
                "kind": "paid_not_rsvpd",
                "payment_id": p["payment_id"],
                "to": p["sender"],
                "text": text,
            }
        )
    return drafts
