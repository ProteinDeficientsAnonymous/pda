from unittest.mock import MagicMock, patch

import pytest
from community.models import Event, EventType, RSVPStatus
from community.rsvps.public_shared import email_details, shows_how_to_show_up
from community.rsvps.status_emails import email_member_rsvp_status
from notifications.email_helpers import (
    MemberRsvpEmailDetails,
    RsvpEmailDetails,
    send_member_rsvp_status_email,
    send_rsvp_confirmation_email,
    send_rsvp_waitlist_promoted_email,
)
from notifications.email_sender import SendResult
from users.models import User

HEADING = "how to show up at pda events"


def _sender():
    sender = MagicMock()
    sender.send.return_value = SendResult(success=True)
    return sender


def _bodies(sender):
    kwargs = sender.send.call_args.kwargs
    return kwargs["text"], kwargs["html"]


def _member_details(include: bool) -> MemberRsvpEmailDetails:
    return MemberRsvpEmailDetails(
        to="m@example.com",
        display_name="Sam",
        event_title="Potluck",
        event_when="saturday",
        event_location="the park",
        event_links=[],
        event_url="https://pda.test/events/potluck",
        include_how_to_show_up=include,
    )


def _public_details(include: bool) -> RsvpEmailDetails:
    return RsvpEmailDetails(
        to="g@example.com",
        display_name="Sam",
        event_title="Potluck",
        event_when="saturday",
        event_location="the park",
        event_links=[],
        manage_url="https://pda.test/rsvp/manage",
        join_url="https://pda.test/join",
        include_how_to_show_up=include,
    )


@pytest.mark.parametrize(
    "event_type, expected",
    [(EventType.OFFICIAL, True), (EventType.CLUB, True), (EventType.COMMUNITY, False)],
)
def test_shows_how_to_show_up_only_for_official_and_club(event_type, expected):
    assert shows_how_to_show_up(Event(event_type=event_type)) is expected


@pytest.mark.parametrize(
    "event_type, expected",
    [(EventType.CLUB, True), (EventType.COMMUNITY, False)],
)
def test_public_email_details_sets_flag_from_event_type(event_type, expected):
    event = Event(title="Potluck", slug="potluck", event_type=event_type)
    details = email_details(event, User(email="g@example.com"), "tok")
    assert details.include_how_to_show_up is expected


@pytest.mark.parametrize(
    "event_type, expected",
    [(EventType.OFFICIAL, True), (EventType.COMMUNITY, False)],
)
def test_member_you_re_in_email_sets_flag_from_event_type(event_type, expected):
    sender = _sender()
    event = Event(title="Potluck", slug="potluck", event_type=event_type)
    with patch("community.rsvps.status_emails.get_email_sender", return_value=sender):
        email_member_rsvp_status(None, event, User(email="m@example.com"), RSVPStatus.ATTENDING)
    for body in _bodies(sender):
        assert (HEADING in body) is expected


@pytest.mark.parametrize("kind", ["attending", "promoted"])
@pytest.mark.parametrize("include", [True, False])
def test_member_status_email(kind, include):
    sender = _sender()
    send_member_rsvp_status_email(sender=sender, details=_member_details(include), kind=kind)
    for body in _bodies(sender):
        assert (HEADING in body) is include
        assert ("stay off your phone" in body) is include


@pytest.mark.parametrize("include", [True, False])
def test_public_confirmation_email(include):
    sender = _sender()
    send_rsvp_confirmation_email(sender=sender, details=_public_details(include), waitlisted=False)
    for body in _bodies(sender):
        assert (HEADING in body) is include


def test_public_confirmation_email_omits_when_waitlisted():
    sender = _sender()
    send_rsvp_confirmation_email(sender=sender, details=_public_details(True), waitlisted=True)
    for body in _bodies(sender):
        assert HEADING not in body


@pytest.mark.parametrize("include", [True, False])
def test_public_waitlist_promoted_email(include):
    sender = _sender()
    send_rsvp_waitlist_promoted_email(sender=sender, details=_public_details(include))
    for body in _bodies(sender):
        assert (HEADING in body) is include
