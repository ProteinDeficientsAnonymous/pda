import pytest
from community.models import EventType, RSVPStatus
from users.permissions import PermissionKey

from tests._auth import auth_headers_for
from tests._public_rsvp_helpers import make_official_event
from tests._users import make_user


@pytest.fixture
def hidden_guest(db):
    return make_user(first_name="Ada", last_name="Lovelace", hide_last_name=True)


def _guest_row(response, user):
    assert response.status_code == 200
    return next(g for g in response.json()["guests"] if g["user_id"] == str(user.id))


@pytest.mark.django_db
class TestManagerSeesHiddenLastName:
    @pytest.mark.parametrize("event_type", [EventType.OFFICIAL, EventType.COMMUNITY])
    def test_cohost_gets_full_name(self, api_client, hidden_guest, event_type):
        host = make_user()
        event = make_official_event(event_type=event_type, created_by=host)
        event.co_hosts.add(host)
        event.rsvps.create(user=hidden_guest, status=RSVPStatus.ATTENDING)

        row = _guest_row(
            api_client.get(f"/api/community/events/{event.id}/", **auth_headers_for(host)),
            hidden_guest,
        )

        assert row["full_name"] == "Ada Lovelace"
        assert row["name"] == "Ada"

    def test_event_manager_gets_full_name(self, api_client, hidden_guest):
        manager = make_user(PermissionKey.MANAGE_EVENTS)
        event = make_official_event()
        event.rsvps.create(user=hidden_guest, status=RSVPStatus.ATTENDING)

        row = _guest_row(
            api_client.get(f"/api/community/events/{event.id}/", **auth_headers_for(manager)),
            hidden_guest,
        )

        assert row["full_name"] == "Ada Lovelace"


@pytest.mark.django_db
class TestNonManagerStillHidden:
    def test_attendee_gets_no_full_name(self, api_client, hidden_guest):
        attendee = make_user()
        event = make_official_event()
        event.rsvps.create(user=attendee, status=RSVPStatus.ATTENDING)
        event.rsvps.create(user=hidden_guest, status=RSVPStatus.ATTENDING)

        row = _guest_row(
            api_client.get(f"/api/community/events/{event.id}/", **auth_headers_for(attendee)),
            hidden_guest,
        )

        assert row["full_name"] is None
        assert row["name"] == "Ada"

    def test_guests_endpoint_keeps_last_name_hidden(self, api_client, hidden_guest):
        attendee = make_user()
        event = make_official_event()
        event.rsvps.create(user=attendee, status=RSVPStatus.ATTENDING)
        event.rsvps.create(user=hidden_guest, status=RSVPStatus.ATTENDING)

        row = _guest_row(
            api_client.get(
                f"/api/community/events/{event.id}/guests/", **auth_headers_for(attendee)
            ),
            hidden_guest,
        )

        assert row["full_name"] is None
        assert "Lovelace" not in row["name"]
