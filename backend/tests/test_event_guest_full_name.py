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
    @pytest.mark.parametrize("event_type", [EventType.OFFICIAL, EventType.CLUB])
    def test_official_or_club_host_gets_full_name(self, api_client, hidden_guest, event_type):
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

    @pytest.mark.parametrize("event_type", EventType.values)
    def test_event_manager_gets_full_name(self, api_client, hidden_guest, event_type):
        manager = make_user(PermissionKey.MANAGE_EVENTS)
        event = make_official_event(event_type=event_type)
        event.rsvps.create(user=hidden_guest, status=RSVPStatus.ATTENDING)

        row = _guest_row(
            api_client.get(f"/api/community/events/{event.id}/", **auth_headers_for(manager)),
            hidden_guest,
        )

        assert row["full_name"] == "Ada Lovelace"


@pytest.mark.django_db
class TestSideQuestHostStillHidden:
    @pytest.fixture
    def host(self):
        return make_user()

    @pytest.fixture
    def side_quest(self, host):
        event = make_official_event(event_type=EventType.COMMUNITY, created_by=host)
        event.co_hosts.add(host)
        return event

    def test_event_detail_hides_last_name(self, api_client, hidden_guest, host, side_quest):
        side_quest.rsvps.create(user=hidden_guest, status=RSVPStatus.ATTENDING)

        response = api_client.get(
            f"/api/community/events/{side_quest.id}/", **auth_headers_for(host)
        )

        row = _guest_row(response, hidden_guest)
        assert row["full_name"] is None
        assert row["name"] == "Ada"
        assert "Lovelace" not in response.content.decode()

    def test_adding_a_member_does_not_reveal_last_name(
        self, api_client, hidden_guest, host, side_quest
    ):
        response = api_client.post(
            f"/api/community/events/{side_quest.id}/rsvps/{hidden_guest.id}/rsvp/",
            {"status": RSVPStatus.MAYBE},
            content_type="application/json",
            **auth_headers_for(host),
        )

        assert _guest_row(response, hidden_guest)["full_name"] is None
        assert "Lovelace" not in response.content.decode()

    @pytest.mark.parametrize("event_type", [EventType.OFFICIAL, EventType.CLUB])
    def test_host_cannot_switch_type_to_reveal_last_name(
        self, api_client, hidden_guest, host, side_quest, event_type
    ):
        side_quest.rsvps.create(user=hidden_guest, status=RSVPStatus.ATTENDING)

        response = api_client.patch(
            f"/api/community/events/{side_quest.id}/",
            {"event_type": event_type},
            content_type="application/json",
            **auth_headers_for(host),
        )

        assert response.status_code == 403
        side_quest.refresh_from_db()
        assert side_quest.event_type == EventType.COMMUNITY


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
