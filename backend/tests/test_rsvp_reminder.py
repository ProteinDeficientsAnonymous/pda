from datetime import datetime, timedelta

import pytest
from community.models import EventStatus, EventType, RSVPStatus
from community.rsvps.reminder import due_rsvp_reminder_events, send_due_rsvp_reminders
from django.core.management import call_command
from django.utils import timezone
from users.models import MembershipStatus

from tests._digest_helpers import make_tentative
from tests._event_feedback_helpers import NOW, TZ
from tests._events import make_event, make_rsvp
from tests._users import make_user

TOMORROW_NOON = datetime(2026, 10, 16, 12, 0, tzinfo=TZ)


def _event(**extra):
    extra.setdefault("start_datetime", TOMORROW_NOON)
    return make_event(title="Vegan Potluck", location="the park", **extra)


@pytest.mark.django_db
class TestDueRsvpReminderEvents:
    @pytest.mark.parametrize("hour", [0, 23])
    def test_includes_events_starting_tomorrow(self, hour):
        event = _event(start_datetime=TOMORROW_NOON.replace(hour=hour))
        assert list(due_rsvp_reminder_events(NOW)) == [event]

    @pytest.mark.parametrize(
        "overrides",
        [
            {"start_datetime": datetime(2026, 10, 15, 23, 0, tzinfo=TZ)},
            {"start_datetime": datetime(2026, 10, 17, 0, 0, tzinfo=TZ)},
            {"status": EventStatus.CANCELLED},
            {"status": EventStatus.DRAFT},
            {"datetime_tbd": True},
            {"rsvp_reminder_sent_at": NOW},
        ],
    )
    def test_excludes_ineligible(self, overrides):
        _event(**overrides)
        assert list(due_rsvp_reminder_events(NOW)) == []


@pytest.mark.django_db
class TestSendDueRsvpReminders:
    def test_emails_reminded_statuses_once(self, fake_email_sender):
        event = _event()
        for status in RSVPStatus:
            make_rsvp(event, make_user(), status)
        make_rsvp(event, make_user(email=""))

        assert send_due_rsvp_reminders(NOW) == 3
        assert send_due_rsvp_reminders(NOW) == 0
        assert fake_email_sender.send.call_count == 3
        event.refresh_from_db()
        assert event.rsvp_reminder_sent_at == NOW

    @pytest.mark.parametrize(
        "make_guest, event_type, link",
        [
            (make_user, EventType.COMMUNITY, "/events/"),
            (lambda: make_tentative("+12025558001"), EventType.OFFICIAL, "/events/"),
            (lambda: make_tentative("+12025558002"), EventType.COMMUNITY, "/events/"),
            (
                lambda: make_user(membership_status=MembershipStatus.NONE),
                EventType.OFFICIAL,
                "/my-rsvps?token=",
            ),
        ],
    )
    def test_link_matches_guest_kind(self, fake_email_sender, make_guest, event_type, link):
        make_rsvp(_event(event_type=event_type), make_guest())
        send_due_rsvp_reminders(NOW)
        assert link in fake_email_sender.send.call_args.kwargs["text"]

    @pytest.mark.parametrize(
        "event_type, shown",
        [
            (EventType.OFFICIAL, True),
            (EventType.CLUB, True),
            (EventType.COMMUNITY, False),
        ],
    )
    def test_how_to_show_up_only_for_official_and_club(self, fake_email_sender, event_type, shown):
        make_rsvp(_event(event_type=event_type), make_user())
        send_due_rsvp_reminders(NOW)
        text = fake_email_sender.send.call_args.kwargs["text"]
        assert ("how to show up at pda events" in text) is shown


@pytest.mark.django_db
def test_command_reports_count(fake_email_sender, capsys):
    call_command("send_rsvp_reminders")
    assert "Sent 0 rsvp reminder(s)" in capsys.readouterr().out


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("before", "archived_ago", "sent"),
    [
        (MembershipStatus.ACTIVE_MEMBER, timedelta(days=1), 1),
        (MembershipStatus.ACTIVE_MEMBER, -timedelta(days=1), 0),
        (MembershipStatus.GUIDELINES_PAUSED, timedelta(days=1), 0),
    ],
    ids=["rsvpd-since-archiving", "rsvpd-before-archiving", "guidelines-paused"],
)
def test_archived_guests(fake_email_sender, before, archived_ago, sent):
    guest = make_user(archived_at=timezone.now() - archived_ago, status_before_archive=before)
    make_rsvp(_event(event_type=EventType.OFFICIAL), guest)
    assert send_due_rsvp_reminders(NOW) == sent
