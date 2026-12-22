import logging
from unittest.mock import MagicMock

import pytest
from community.events import blasts
from community.models import Event, EventEmailBlast, EventRSVP, RSVPStatus
from community.validation import Code
from notifications._console_sender import ConsoleSender
from notifications._routing_email_sender import RoutingEmailSender
from notifications.email_sender import EmailStream
from notifications.email_types import TEST_EMAIL_DOMAIN, BatchSendResult
from users.models import User
from users.permissions import PermissionKey

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for
from tests._time import future_iso
from tests._users import make_user

BLAST_URL = "/api/community/events/{event_id}/email-blast/"


@pytest.fixture
def host_user(db):

    return User.objects.create_user(
        phone_number="+14155550199",
        password="hostpass123",
        first_name="Event",
        last_name="Host",
        email="host@example.com",
    )


@pytest.fixture
def host_headers(host_user):

    return auth_headers_for(host_user)


@pytest.fixture
def other_user(db):

    return User.objects.create_user(
        phone_number="+14155550200",
        password="otherpass123",
        first_name="Random",
        last_name="Member",
        email="other@example.com",
    )


@pytest.fixture
def other_headers(other_user):

    return auth_headers_for(other_user)


@pytest.fixture
def event_with_attendees(db, host_user):
    """An event hosted by ``host_user`` with a spread of RSVP statuses.

    - attending_one: has email
    - attending_two: NO email (should be skipped)
    - maybe_member: has email
    - cant_go_member: has email
    """

    event = Event.objects.create(
        title="Potluck in the Park",
        description="Bring a dish",
        start_datetime=future_iso(days=10),
        end_datetime=future_iso(days=10, hours=2),
        location="The Park",
        created_by=host_user,
        rsvp_enabled=True,
    )
    attending_one = User.objects.create_user(
        phone_number="+14155550301",
        password="x",
        first_name="Attend",
        last_name="One",
        email="a1@example.com",
    )
    attending_two = User.objects.create_user(
        phone_number="+14155550302",
        password="x",
        first_name="Attend",
        last_name="Two",
        email="",
    )
    maybe_member = User.objects.create_user(
        phone_number="+14155550303",
        password="x",
        first_name="Maybe",
        email="maybe@example.com",
    )
    cant_go_member = User.objects.create_user(
        phone_number="+14155550304",
        password="x",
        first_name="CantGo",
        email="cant@example.com",
    )
    EventRSVP.objects.create(event=event, user=attending_one, status=RSVPStatus.ATTENDING)
    EventRSVP.objects.create(event=event, user=attending_two, status=RSVPStatus.ATTENDING)
    EventRSVP.objects.create(event=event, user=maybe_member, status=RSVPStatus.MAYBE)
    EventRSVP.objects.create(event=event, user=cant_go_member, status=RSVPStatus.CANT_GO)
    return event


@pytest.fixture
def sender(fake_email_sender):
    fake_email_sender.send_batch.side_effect = lambda recipients, *_args: BatchSendResult(
        accepted=len(recipients)
    )
    return fake_email_sender


def _batch_recipients(sender) -> list[str]:
    return sender.send_batch.call_args.args[0]


def _payload(**overrides):
    base = {"subject": "schedule update", "message": "we moved to 6pm"}
    base.update(overrides)
    return base


@pytest.mark.django_db
class TestEmailBlastAuth:
    def test_unauthenticated_blocked(self, api_client, event_with_attendees):
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(),
            content_type="application/json",
        )
        assert response.status_code == 401

    def test_non_host_blocked(self, api_client, event_with_attendees, other_headers):
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(),
            content_type="application/json",
            **other_headers,
        )
        assert response.status_code == 403
        assert_error_code(response, Code.Perm.DENIED)

    def test_unknown_event_404(self, api_client, host_headers):
        response = api_client.post(
            BLAST_URL.format(event_id="00000000-0000-0000-0000-000000000000"),
            _payload(),
            content_type="application/json",
            **host_headers,
        )
        assert response.status_code == 404
        assert_error_code(response, Code.Event.NOT_FOUND)

    def test_co_host_can_send(
        self, api_client, event_with_attendees, other_user, other_headers, sender
    ):
        event_with_attendees.co_hosts.add(other_user)
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(),
            content_type="application/json",
            **other_headers,
        )
        assert response.status_code == 200

    def test_manage_events_permission_can_send(self, api_client, event_with_attendees, sender):

        manager = make_user(PermissionKey.MANAGE_EVENTS)
        headers = auth_headers_for(manager)
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(),
            content_type="application/json",
            **headers,
        )
        assert response.status_code == 200


@pytest.mark.django_db
class TestEmailBlastSending:
    def test_default_audience_includes_cant_go_and_skips_no_email(
        self, api_client, event_with_attendees, host_headers, sender
    ):
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(),
            content_type="application/json",
            **host_headers,
        )
        assert response.status_code == 200
        data = response.json()
        # attending_one + maybe + cant_go = 3 sent; attending_two has no email.
        assert data["sent_count"] == 3
        assert data["skipped_no_email_count"] == 1
        assert data["failed_count"] == 0
        assert sorted(_batch_recipients(sender)) == [
            "a1@example.com",
            "cant@example.com",
            "maybe@example.com",
        ]

    def test_addresses_not_leaked_across_recipients(
        self, api_client, event_with_attendees, host_headers, sender
    ):
        api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(),
            content_type="application/json",
            **host_headers,
        )
        # One batch call; send_batch gives each address its own message version.
        sender.send.assert_not_called()
        assert sender.send_batch.call_count == 1
        assert all("," not in to for to in _batch_recipients(sender))

    def test_uses_bulk_email_stream(
        self, api_client, event_with_attendees, host_headers, sender, monkeypatch
    ):
        """A blast fans out to every rsvp — it must not spend transactional quota."""

        spy = MagicMock(return_value=sender)
        monkeypatch.setattr(blasts, "get_email_sender", spy)
        api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(),
            content_type="application/json",
            **host_headers,
        )
        assert spy.call_args.args[0] is EmailStream.BULK

    def test_test_domain_recipients_never_reach_provider(
        self, api_client, event_with_attendees, host_headers, monkeypatch
    ):
        seeded = User.objects.create_user(
            phone_number="+14155550305", password="x", email=f"seed@{TEST_EMAIL_DOMAIN}"
        )
        EventRSVP.objects.create(event=event_with_attendees, user=seeded, status=RSVPStatus.MAYBE)
        provider = MagicMock()
        provider.send_batch.side_effect = lambda recipients, *_args: BatchSendResult(
            accepted=len(recipients)
        )
        routing = RoutingEmailSender(provider=provider, log_only=ConsoleSender())
        monkeypatch.setattr(blasts, "get_email_sender", lambda _stream: routing)
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(),
            content_type="application/json",
            **host_headers,
        )
        assert response.json()["sent_count"] == 4
        assert provider.send_batch.call_count == 1
        assert f"seed@{TEST_EMAIL_DOMAIN}" not in provider.send_batch.call_args.args[0]

    def test_audience_narrowing_filter(
        self, api_client, event_with_attendees, host_headers, sender
    ):
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(audience=[RSVPStatus.ATTENDING.value]),
            content_type="application/json",
            **host_headers,
        )
        assert response.status_code == 200
        data = response.json()
        # Only the two attending RSVPs match; one of them has no email.
        assert data["sent_count"] == 1
        assert data["skipped_no_email_count"] == 1
        assert _batch_recipients(sender) == ["a1@example.com"]

    def test_invalid_audience_400(self, api_client, event_with_attendees, host_headers, sender):
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(audience=["bogus_status"]),
            content_type="application/json",
            **host_headers,
        )
        assert response.status_code == 400
        assert_error_code(response, Code.Event.BLAST_INVALID_AUDIENCE)

    def test_email_includes_event_link(
        self, api_client, event_with_attendees, host_headers, sender, settings
    ):
        settings.FRONTEND_BASE_URL = "https://pda.example.com"
        api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(),
            content_type="application/json",
            **host_headers,
        )
        event_url = f"https://pda.example.com/events/{event_with_attendees.slug}"
        _recipients, _subject, html, text = sender.send_batch.call_args.args
        assert event_url in text
        assert event_url in html

    def test_plaintext_body_preserves_special_characters(
        self, api_client, event_with_attendees, host_headers, sender
    ):
        # The plaintext alternative must not HTML-escape free-form host text —
        # `&`, `<`, `>` are common in real messages.
        api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(message="tom & jerry: 5 < 10"),
            content_type="application/json",
            **host_headers,
        )
        _recipients, _subject, html, text = sender.send_batch.call_args.args
        assert "tom & jerry: 5 < 10" in text
        assert "&amp;" not in text
        # The HTML part, by contrast, must escape it.
        assert "tom &amp; jerry" in html

    def test_signoff_appends_sender_name_by_default(
        self, api_client, event_with_attendees, host_headers, sender
    ):
        api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(),
            content_type="application/json",
            **host_headers,
        )
        _recipients, _subject, html, text = sender.send_batch.call_args.args
        assert "we moved to 6pm\n\n— event host" in text
        assert "— event host" in html
        assert EventEmailBlast.objects.get().body == "we moved to 6pm"

    def test_signoff_omitted_when_unchecked(
        self, api_client, event_with_attendees, host_headers, sender
    ):
        api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(include_signoff=False),
            content_type="application/json",
            **host_headers,
        )
        _recipients, _subject, html, text = sender.send_batch.call_args.args
        assert "event host" not in text
        assert "event host" not in html

    def test_no_recipients_400(self, api_client, host_user, host_headers, sender):
        event = Event.objects.create(
            title="Empty Event",
            start_datetime=future_iso(days=5),
            end_datetime=future_iso(days=5, hours=1),
            location="Nowhere",
            created_by=host_user,
            rsvp_enabled=True,
        )
        response = api_client.post(
            BLAST_URL.format(event_id=event.id),
            _payload(),
            content_type="application/json",
            **host_headers,
        )
        assert response.status_code == 400
        assert_error_code(response, Code.Event.BLAST_NO_RECIPIENTS)

    def test_failed_and_unknown_count_as_failed(
        self, api_client, event_with_attendees, host_headers, sender
    ):
        sender.send_batch.side_effect = None
        sender.send_batch.return_value = BatchSendResult(accepted=1, failed=1, unknown=1)
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(),
            content_type="application/json",
            **host_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["sent_count"] == 1
        assert data["failed_count"] == 2
        blast = EventEmailBlast.objects.get(event=event_with_attendees)
        assert blast.recipient_count == 1
        assert blast.failed_count == 2

    def test_send_exception_counts_all_as_failed(
        self, api_client, event_with_attendees, host_headers, sender
    ):
        sender.send_batch.side_effect = RuntimeError("brevo blew up")
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(),
            content_type="application/json",
            **host_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["failed_count"] == 3
        assert data["sent_count"] == 0


@pytest.mark.django_db
class TestEmailBlastRecordAndAudit:
    def test_blast_record_persisted(
        self, api_client, event_with_attendees, host_user, host_headers, sender
    ):
        api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(subject="big news", message="read me"),
            content_type="application/json",
            **host_headers,
        )
        blast = EventEmailBlast.objects.get(event=event_with_attendees)
        assert blast.sender_id == host_user.id
        assert blast.subject == "big news"
        assert blast.body == "read me"
        assert blast.recipient_count == 3
        assert blast.skipped_no_email_count == 1
        assert blast.failed_count == 0

    def test_audit_log_written(self, api_client, event_with_attendees, host_headers, sender):
        # The pda.audit logger has propagate=False, so caplog's root handler
        # never sees it — attach a capturing handler directly to that logger.
        records: list[logging.LogRecord] = []

        class _Capture(logging.Handler):
            def emit(self, record):
                records.append(record)

        audit_logger = logging.getLogger("pda.audit")
        handler = _Capture()
        audit_logger.addHandler(handler)
        try:
            api_client.post(
                BLAST_URL.format(event_id=event_with_attendees.id),
                _payload(),
                content_type="application/json",
                **host_headers,
            )
        finally:
            audit_logger.removeHandler(handler)

        match = next(
            (r for r in records if getattr(r, "action", None) == "event_email_blast_sent"), None
        )
        assert match is not None
        assert match.target_id == str(event_with_attendees.id)
        assert match.details["sent_count"] == 3


@pytest.mark.django_db
class TestEmailBlastValidationAndRateLimit:
    def test_empty_subject_422(self, api_client, event_with_attendees, host_headers, sender):
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(subject=""),
            content_type="application/json",
            **host_headers,
        )
        assert response.status_code == 422

    def test_empty_message_422(self, api_client, event_with_attendees, host_headers, sender):
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(message=""),
            content_type="application/json",
            **host_headers,
        )
        assert response.status_code == 422

    def test_oversized_subject_422(self, api_client, event_with_attendees, host_headers, sender):
        response = api_client.post(
            BLAST_URL.format(event_id=event_with_attendees.id),
            _payload(subject="x" * 151),
            content_type="application/json",
            **host_headers,
        )
        assert response.status_code == 422

    def test_rate_limited_after_five_in_window(
        self, api_client, event_with_attendees, host_headers, sender
    ):
        url = BLAST_URL.format(event_id=event_with_attendees.id)
        for _ in range(5):
            ok = api_client.post(url, _payload(), content_type="application/json", **host_headers)
            assert ok.status_code == 200
        sixth = api_client.post(url, _payload(), content_type="application/json", **host_headers)
        assert sixth.status_code == 429
        assert_error_code(sixth, Code.Rate.LIMITED)
