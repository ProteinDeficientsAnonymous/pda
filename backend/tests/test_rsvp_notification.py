import pytest
from community.models import Event, RSVPStatus
from notifications.models import Notification, NotificationType
from users.models import User

from tests._auth import auth_headers_for
from tests._public_rsvp_helpers import make_official_event, post
from tests._time import future_iso


@pytest.fixture
def host_user(db):
    return User.objects.create_user(
        phone_number="+17025550010",
        password="hostpass",
        first_name="Host",
        last_name="User",
    )


@pytest.fixture
def member_user(db):
    return User.objects.create_user(
        phone_number="+17025550011",
        password="memberpass",
        first_name="Member",
        last_name="User",
    )


@pytest.fixture
def event_with_host(db, host_user):
    return Event.objects.create(
        title="Test Event",
        description="Event for testing RSVP notifications",
        start_datetime=future_iso(days=30),
        end_datetime=future_iso(days=30, hours=2),
        location="Test Location",
        rsvp_enabled=True,
        created_by=host_user,
    )


@pytest.mark.django_db
class TestRsvpNotifications:
    def test_rsvp_attending_notifies_host(
        self, api_client, member_user, event_with_host, host_user
    ):
        auth_headers = auth_headers_for(member_user)

        response = api_client.post(
            f"/api/community/events/{event_with_host.id}/rsvp/",
            {"status": RSVPStatus.ATTENDING},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200

        notifications = Notification.objects.filter(
            recipient=host_user,
            notification_type=NotificationType.RSVP_STATUS_CHANGED,
            event=event_with_host,
            related_user=member_user,
        )
        assert notifications.exists()
        assert "is going" in notifications.first().message

    def test_rsvp_maybe_notifies_host(self, api_client, member_user, event_with_host, host_user):
        auth_headers = auth_headers_for(member_user)

        response = api_client.post(
            f"/api/community/events/{event_with_host.id}/rsvp/",
            {"status": RSVPStatus.MAYBE},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200

        notifications = Notification.objects.filter(
            recipient=host_user,
            notification_type=NotificationType.RSVP_STATUS_CHANGED,
            event=event_with_host,
            related_user=member_user,
        )
        assert notifications.exists()
        assert "might go" in notifications.first().message

    def test_rsvp_cant_go_notifies_host(self, api_client, member_user, event_with_host, host_user):
        auth_headers = auth_headers_for(member_user)

        response = api_client.post(
            f"/api/community/events/{event_with_host.id}/rsvp/",
            {"status": RSVPStatus.CANT_GO},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200

        notifications = Notification.objects.filter(
            recipient=host_user,
            notification_type=NotificationType.RSVP_STATUS_CHANGED,
            event=event_with_host,
            related_user=member_user,
        )
        assert notifications.exists()
        assert "can't go" in notifications.first().message

    def test_rsvp_cant_go_with_note_skips_status_notification(
        self, api_client, member_user, event_with_host, host_user
    ):
        """A can't-go note already notifies via notify_rsvp_declined_note — no duplicate."""
        auth_headers = auth_headers_for(member_user)

        response = api_client.post(
            f"/api/community/events/{event_with_host.id}/rsvp/",
            {"status": RSVPStatus.CANT_GO, "comment": "sorry, can't make it"},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200

        assert not Notification.objects.filter(
            recipient=host_user,
            notification_type=NotificationType.RSVP_STATUS_CHANGED,
            event=event_with_host,
        ).exists()
        assert Notification.objects.filter(
            recipient=host_user,
            notification_type=NotificationType.RSVP_DECLINED_NOTE,
            event=event_with_host,
        ).exists()

    def test_rsvp_waitlisted_notifies_host(self, api_client, member_user, host_user):
        full_event = Event.objects.create(
            title="Full Event",
            description="Event at capacity",
            start_datetime=future_iso(days=30),
            end_datetime=future_iso(days=30, hours=2),
            location="Test Location",
            rsvp_enabled=True,
            created_by=host_user,
            max_attendees=0,
        )
        auth_headers = auth_headers_for(member_user)

        response = api_client.post(
            f"/api/community/events/{full_event.id}/rsvp/",
            {"status": RSVPStatus.ATTENDING},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["my_rsvp"] == RSVPStatus.WAITLISTED

        notifications = Notification.objects.filter(
            recipient=host_user,
            notification_type=NotificationType.RSVP_STATUS_CHANGED,
            event=full_event,
            related_user=member_user,
        )
        assert notifications.exists()
        assert "joined the waitlist" in notifications.first().message

    def test_rsvp_host_self_rsvp_no_notification(self, api_client, event_with_host, host_user):
        auth_headers = auth_headers_for(host_user)

        response = api_client.post(
            f"/api/community/events/{event_with_host.id}/rsvp/",
            {"status": RSVPStatus.ATTENDING},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200

        notifications = Notification.objects.filter(
            recipient=host_user,
            notification_type=NotificationType.RSVP_STATUS_CHANGED,
            event=event_with_host,
        )
        assert not notifications.exists()


@pytest.mark.django_db
class TestPublicRsvpNotifications:
    def test_public_rsvp_notifies_host(self, api_client, host_user, fake_email_sender):
        event = make_official_event(created_by=host_user)

        response = post(api_client, event, first_name="Sam", last_name="Green")
        assert response.status_code == 200

        notification = Notification.objects.get(
            recipient=host_user,
            notification_type=NotificationType.RSVP_STATUS_CHANGED,
            event=event,
        )
        assert notification.related_user.phone_number == "+14155550123"
        assert notification.message == f"Sam Green is going to {event.title}"

    def test_public_cant_go_with_note_skips_status_notification(
        self, api_client, host_user, fake_email_sender
    ):
        event = make_official_event(created_by=host_user)

        response = post(api_client, event, status=RSVPStatus.CANT_GO, comment="next time")
        assert response.status_code == 200

        assert not Notification.objects.filter(
            recipient=host_user, notification_type=NotificationType.RSVP_STATUS_CHANGED
        ).exists()
        assert Notification.objects.filter(
            recipient=host_user, notification_type=NotificationType.RSVP_DECLINED_NOTE
        ).exists()
