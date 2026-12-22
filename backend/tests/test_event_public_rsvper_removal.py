import pytest
from community.models import EventRSVP, EventType, RSVPStatus
from community.validation import Code
from django.utils import timezone
from notifications.email_sender import SendResult
from users.models import MembershipStatus, User

from tests._asserts import assert_error_code
from tests._public_rsvp_helpers import (
    LIMITED_USER_FACTORIES,
    make_official_event,
    make_public_rsvper,
)
from tests._users import make_user


def _patch_official_off(api_client, event, headers, **extra):
    return api_client.patch(
        f"/api/community/events/{event.id}/",
        {"event_type": EventType.COMMUNITY, **extra},
        content_type="application/json",
        **headers,
    )


@pytest.mark.django_db
class TestPublicRsvperRemovalOnIneligibleEvent:
    @pytest.mark.parametrize(
        "status",
        [RSVPStatus.ATTENDING, RSVPStatus.WAITLISTED, RSVPStatus.MAYBE, RSVPStatus.CANT_GO],
    )
    def test_force_removes_public_rsvper_of_any_status(
        self, api_client, manage_events_headers, fake_email_sender, status
    ):
        event = make_official_event()
        public_rsvper = make_public_rsvper("+14155559001", "removed@e.com")
        EventRSVP.objects.create(event=event, user=public_rsvper, status=status)

        response = _patch_official_off(api_client, event, manage_events_headers, force=True)

        assert response.status_code == 200
        rsvp = EventRSVP.objects.get(event=event, user=public_rsvper)
        assert rsvp.status == RSVPStatus.REMOVED

    def test_without_force_rejected_with_count_and_no_changes(
        self, api_client, manage_events_headers, fake_email_sender
    ):
        event = make_official_event()
        make_public_rsvper("+14155559002", "one@e.com")
        make_public_rsvper("+14155559003", "two@e.com")
        for phone, email in [("+14155559002", "one@e.com"), ("+14155559003", "two@e.com")]:
            EventRSVP.objects.create(
                event=event, user=User.objects.get(email=email), status=RSVPStatus.ATTENDING
            )

        response = _patch_official_off(api_client, event, manage_events_headers)

        assert response.status_code == 409
        assert_error_code(response, Code.Event.WOULD_REMOVE_NON_MEMBERS)
        assert response.json()["detail"][0]["params"]["count"] == 2
        event.refresh_from_db()
        assert event.event_type == EventType.OFFICIAL

    def test_member_rsvps_untouched(
        self, api_client, manage_events_headers, fake_email_sender, test_user
    ):
        event = make_official_event()
        EventRSVP.objects.create(event=event, user=test_user, status=RSVPStatus.ATTENDING)
        public_rsvper = make_public_rsvper("+14155559004", "nm@e.com")
        EventRSVP.objects.create(event=event, user=public_rsvper, status=RSVPStatus.ATTENDING)

        response = _patch_official_off(api_client, event, manage_events_headers, force=True)

        assert response.status_code == 200
        assert EventRSVP.objects.get(event=event, user=test_user).status == RSVPStatus.ATTENDING
        assert EventRSVP.objects.get(event=event, user=public_rsvper).status == RSVPStatus.REMOVED

    def test_removal_sends_best_effort_email(
        self, api_client, manage_events_headers, fake_email_sender
    ):
        event = make_official_event()
        public_rsvper = make_public_rsvper("+14155559005", "emailme@e.com")
        EventRSVP.objects.create(event=event, user=public_rsvper, status=RSVPStatus.ATTENDING)

        response = _patch_official_off(api_client, event, manage_events_headers, force=True)

        assert response.status_code == 200
        calls = [
            c for c in fake_email_sender.send.call_args_list if c.kwargs["to"] == "emailme@e.com"
        ]
        assert len(calls) == 1
        assert "removed" in calls[0].kwargs["subject"]

    def test_email_failure_does_not_roll_back_removal(
        self, api_client, manage_events_headers, fake_email_sender
    ):

        fake_email_sender.send.return_value = SendResult(success=False, error="boom")
        event = make_official_event()
        public_rsvper = make_public_rsvper("+14155559006", "failmail@e.com")
        EventRSVP.objects.create(event=event, user=public_rsvper, status=RSVPStatus.ATTENDING)

        response = _patch_official_off(api_client, event, manage_events_headers, force=True)

        assert response.status_code == 200
        assert EventRSVP.objects.get(event=event, user=public_rsvper).status == RSVPStatus.REMOVED

    def test_edit_that_stays_eligible_never_triggers_check(
        self, api_client, manage_events_headers, fake_email_sender
    ):
        event = make_official_event()
        public_rsvper = make_public_rsvper("+14155559007", "stays@e.com")
        EventRSVP.objects.create(event=event, user=public_rsvper, status=RSVPStatus.ATTENDING)

        response = api_client.patch(
            f"/api/community/events/{event.id}/",
            {"title": "Still official, still eligible"},
            content_type="application/json",
            **manage_events_headers,
        )

        assert response.status_code == 200
        assert EventRSVP.objects.get(event=event, user=public_rsvper).status == RSVPStatus.ATTENDING

    def test_edit_on_already_ineligible_event_never_triggers_check(
        self, api_client, manage_events_headers, fake_email_sender
    ):
        event = make_official_event(event_type=EventType.COMMUNITY)
        public_rsvper = make_public_rsvper("+14155559008", "already@e.com")
        EventRSVP.objects.create(event=event, user=public_rsvper, status=RSVPStatus.ATTENDING)

        response = api_client.patch(
            f"/api/community/events/{event.id}/",
            {"title": "Already ineligible, no-op check"},
            content_type="application/json",
            **manage_events_headers,
        )

        assert response.status_code == 200
        assert EventRSVP.objects.get(event=event, user=public_rsvper).status == RSVPStatus.ATTENDING

    def test_cancelling_event_does_not_trigger_removal(
        self, api_client, manage_events_headers, fake_email_sender
    ):
        """Cancelling also flips eligibility false but must not double-notify."""
        event = make_official_event()
        public_rsvper = make_public_rsvper("+14155559009", "cancelled@e.com")
        EventRSVP.objects.create(event=event, user=public_rsvper, status=RSVPStatus.ATTENDING)

        response = api_client.patch(
            f"/api/community/events/{event.id}/",
            {"status": "cancelled"},
            content_type="application/json",
            **manage_events_headers,
        )

        assert response.status_code == 200
        assert EventRSVP.objects.get(event=event, user=public_rsvper).status == RSVPStatus.ATTENDING


def _emails_to(fake_email_sender, to):
    return [c for c in fake_email_sender.send.call_args_list if c.kwargs["to"] == to]


@pytest.mark.django_db
@LIMITED_USER_FACTORIES
class TestLimitedUserOnIneligibleEvent:
    def test_limited_user_kept_when_event_stays_official(
        self, api_client, manage_events_headers, fake_email_sender, make_limited
    ):
        event = make_official_event()
        limited = make_limited("+14155559020", "signed_in@e.com")
        public_rsvper = make_public_rsvper("+14155559021", "public@e.com")
        for user in (limited, public_rsvper):
            EventRSVP.objects.create(event=event, user=user, status=RSVPStatus.ATTENDING)

        response = api_client.patch(
            f"/api/community/events/{event.id}/",
            {"rsvp_enabled": False, "force": True},
            content_type="application/json",
            **manage_events_headers,
        )

        assert response.status_code == 200
        assert EventRSVP.objects.get(event=event, user=limited).status == RSVPStatus.ATTENDING
        assert EventRSVP.objects.get(event=event, user=public_rsvper).status == RSVPStatus.REMOVED
        assert _emails_to(fake_email_sender, "signed_in@e.com") == []

    def test_limited_user_not_counted_toward_removal_conflict(
        self, api_client, manage_events_headers, fake_email_sender, make_limited
    ):
        event = make_official_event()
        limited = make_limited("+14155559022", "signed_in2@e.com")
        EventRSVP.objects.create(event=event, user=limited, status=RSVPStatus.ATTENDING)

        response = api_client.patch(
            f"/api/community/events/{event.id}/",
            {"rsvp_enabled": False},
            content_type="application/json",
            **manage_events_headers,
        )

        assert response.status_code == 200

    def test_limited_user_removed_from_community_event_without_email(
        self, api_client, manage_events_headers, fake_email_sender, make_limited
    ):
        event = make_official_event()
        limited = make_limited("+14155559023", "signed_in3@e.com")
        EventRSVP.objects.create(event=event, user=limited, status=RSVPStatus.ATTENDING)

        response = _patch_official_off(api_client, event, manage_events_headers, force=True)

        assert response.status_code == 200
        assert EventRSVP.objects.get(event=event, user=limited).status == RSVPStatus.REMOVED
        assert _emails_to(fake_email_sender, "signed_in3@e.com") == []


@pytest.mark.django_db
class TestArchivedGuestOnIneligibleEvent:
    @pytest.mark.parametrize(
        ("status", "after"),
        [
            (RSVPStatus.ATTENDING, RSVPStatus.REMOVED),
            (RSVPStatus.CANT_GO, RSVPStatus.CANT_GO),
        ],
    )
    def test_removes_an_archived_guest_who_is_still_going(
        self, api_client, manage_events_headers, fake_email_sender, status, after
    ):
        event = make_official_event()
        archived = make_user(
            archived_at=timezone.now(), status_before_archive=MembershipStatus.ACTIVE_MEMBER
        )
        rsvp = EventRSVP.objects.create(event=event, user=archived, status=status)

        response = _patch_official_off(api_client, event, manage_events_headers, force=True)

        assert response.status_code == 200
        rsvp.refresh_from_db()
        assert rsvp.status == after
        assert fake_email_sender.send.called is (after == RSVPStatus.REMOVED)
