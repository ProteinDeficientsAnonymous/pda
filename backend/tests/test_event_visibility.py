"""Tests for event public/auth visibility and invite-only access control."""

import secrets
from datetime import timedelta

import pytest
from community.models import (
    Event,
    EventCoHostInvite,
    EventRSVP,
    EventType,
    PageVisibility,
    RSVPStatus,
)
from community.validation import Code
from django.utils import timezone
from users.models import User
from users.permissions import PermissionKey
from users.roles import Role

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for


@pytest.fixture
def official_event_user(db):
    """A user with tag_official_event permission."""
    user = User.objects.create_user(
        phone_number="+14155559999",
        password="officialpass123",
        first_name="Official",
        last_name="Tagger",
    )
    role = Role.objects.create(
        name="official_tagger", permissions=[PermissionKey.TAG_OFFICIAL_EVENT]
    )
    user.roles.add(role)
    return user


@pytest.fixture
def official_event_headers(official_event_user):
    return auth_headers_for(official_event_user)


@pytest.mark.django_db
class TestEventVisibility:
    def test_events_public(self, api_client):
        response = api_client.get("/api/community/events/")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_events_authenticated(self, api_client, auth_headers):
        response = api_client.get("/api/community/events/", **auth_headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_events_hide_location_from_anonymous(self, api_client, auth_headers, test_user):
        event = Event.objects.create(
            title="A",
            start_datetime=timezone.now(),
            location="18 Willow House",
            latitude="40.712776",
            longitude="-74.005974",
            created_by=test_user,
        )
        eid = str(event.id)

        def pick(path, **headers):
            body = api_client.get(path, **headers).json()
            body = next(row for row in body if row["id"] == eid) if isinstance(body, list) else body
            return body["location"], body.get("latitude"), body.get("longitude")

        assert pick("/api/community/events/") == ("", None, None)
        assert pick("/api/community/events/", **auth_headers)[0] == "18 Willow House"
        path = f"/api/community/events/{eid}/"
        assert pick(path) == ("", None, None)
        location, latitude, longitude = pick(path, **auth_headers)
        assert location == "18 Willow House"
        assert (latitude, longitude) == pytest.approx((40.712776, -74.005974))
        ics = api_client.get(f"/api/community/events/{eid}/ics/").content
        assert b"18 Willow House" not in ics and b"LOCATION" not in ics


@pytest.mark.django_db
class TestInviteOnlyVisibility:
    """Tests for invite_only PageVisibility — events hidden from non-invited members."""

    def _make_invite_only_event(self, creator, co_host=None, invited_user=None):
        future = timezone.now() + timedelta(days=7)
        event = Event.objects.create(
            title="Secret Gathering",
            start_datetime=future,
            end_datetime=future + timedelta(hours=2),
            visibility=PageVisibility.INVITE_ONLY,
            created_by=creator,
        )
        if co_host:
            event.co_hosts.add(co_host)
        if invited_user:
            event.invited_users.add(invited_user)
        return event

    def _make_user(self, phone, name):
        return User.objects.create_user(phone_number=phone, password="pass123", first_name=name)

    def test_list_hides_invite_only_from_non_invited(self, api_client, test_user):
        creator = self._make_user("+12025550201", "Creator")
        event = self._make_invite_only_event(creator)
        response = api_client.get("/api/community/events/", **auth_headers_for(test_user))
        assert response.status_code == 200
        ids = [e["id"] for e in response.json()]
        assert str(event.id) not in ids

    def test_list_hides_invite_only_from_anonymous(self, api_client, test_user):
        creator = self._make_user("+12025550202", "Creator2")
        event = self._make_invite_only_event(creator)
        response = api_client.get("/api/community/events/")
        assert response.status_code == 200
        ids = [e["id"] for e in response.json()]
        assert str(event.id) not in ids

    def test_list_shows_invite_only_to_creator(self, api_client, test_user):
        event = self._make_invite_only_event(test_user)
        response = api_client.get("/api/community/events/", **auth_headers_for(test_user))
        assert response.status_code == 200
        ids = [e["id"] for e in response.json()]
        assert str(event.id) in ids

    def test_list_shows_invite_only_to_co_host(self, api_client, test_user):
        creator = self._make_user("+12025550203", "Creator3")
        event = self._make_invite_only_event(creator, co_host=test_user)
        response = api_client.get("/api/community/events/", **auth_headers_for(test_user))
        assert response.status_code == 200
        ids = [e["id"] for e in response.json()]
        assert str(event.id) in ids

    def test_list_shows_invite_only_to_invited_user(self, api_client, test_user):
        creator = self._make_user("+12025550204", "Creator4")
        event = self._make_invite_only_event(creator, invited_user=test_user)
        response = api_client.get("/api/community/events/", **auth_headers_for(test_user))
        assert response.status_code == 200
        ids = [e["id"] for e in response.json()]
        assert str(event.id) in ids

    def test_list_shows_invite_only_to_manage_events_user(
        self, api_client, manage_events_user, manage_events_headers
    ):
        creator = self._make_user("+12025550205", "Creator5")
        event = self._make_invite_only_event(creator)
        response = api_client.get("/api/community/events/", **manage_events_headers)
        assert response.status_code == 200
        ids = [e["id"] for e in response.json()]
        assert str(event.id) in ids

    def test_get_event_403_for_non_invited(self, api_client, test_user):
        creator = self._make_user("+12025550206", "Creator6")
        event = self._make_invite_only_event(creator)
        response = api_client.get(
            f"/api/community/events/{event.id}/", **auth_headers_for(test_user)
        )
        assert response.status_code == 403
        err = assert_error_code(response, Code.Event.PERM_DENIED)
        assert err["params"]["action"] == "view_invite_only_event"

    def test_get_event_404_for_anonymous(self, api_client, test_user):
        # 404 like members-only, so anon can't confirm a private event exists
        creator = self._make_user("+12025550207", "Creator7")
        event = self._make_invite_only_event(creator)
        response = api_client.get(f"/api/community/events/{event.id}/")
        assert response.status_code == 404
        assert_error_code(response, Code.Event.NOT_FOUND)

    def test_get_event_200_for_invited_user(self, api_client, test_user):
        creator = self._make_user("+12025550208", "Creator8")
        event = self._make_invite_only_event(creator, invited_user=test_user)
        response = api_client.get(
            f"/api/community/events/{event.id}/", **auth_headers_for(test_user)
        )
        assert response.status_code == 200

    def test_get_event_200_for_creator(self, api_client, test_user):
        event = self._make_invite_only_event(test_user)
        response = api_client.get(
            f"/api/community/events/{event.id}/", **auth_headers_for(test_user)
        )
        assert response.status_code == 200

    def test_get_event_200_for_co_host(self, api_client, test_user):
        creator = self._make_user("+12025550209", "Creator9")
        event = self._make_invite_only_event(creator, co_host=test_user)
        response = api_client.get(
            f"/api/community/events/{event.id}/", **auth_headers_for(test_user)
        )
        assert response.status_code == 200

    def test_invited_list_hidden_from_invited_user(self, api_client, test_user):
        # Invited-but-non-host users can open the event (they pass the
        # invite-only gate) but the invited-list itself is host/cohost/admin
        # only — they shouldn't see who else was invited.
        creator = self._make_user("+12025550210", "Creator10")
        event = self._make_invite_only_event(creator, invited_user=test_user)
        response = api_client.get(
            f"/api/community/events/{event.id}/", **auth_headers_for(test_user)
        )
        assert response.status_code == 200
        assert response.json()["invited_user_ids"] == []

    def test_invited_list_hidden_for_regular_public_event(self, api_client, test_user):
        creator = self._make_user("+12025550211", "Creator11")
        event = Event.objects.create(
            title="Public Event",
            start_datetime=timezone.now(),
            end_datetime=timezone.now(),
            visibility=PageVisibility.PUBLIC,
            created_by=creator,
        )
        event.invited_users.add(test_user)
        response = api_client.get(
            f"/api/community/events/{event.id}/", **auth_headers_for(test_user)
        )
        assert response.status_code == 200
        assert response.json()["invited_user_ids"] == []

    def test_rsvp_blocked_for_non_invited(self, api_client, test_user):
        creator = self._make_user("+12025550212", "Creator12")
        event = self._make_invite_only_event(creator)
        event.rsvp_enabled = True
        event.save(update_fields=["rsvp_enabled"])
        response = api_client.post(
            f"/api/community/events/{event.id}/rsvp/",
            {"status": "attending"},
            content_type="application/json",
            **auth_headers_for(test_user),
        )
        # RSVP now reuses the same read-visibility enforcement as get_event, so
        # an invite-only event a member can't see returns 403 (consistent with
        # the GET path) rather than the old bespoke 404.
        assert response.status_code == 403

    def test_rsvp_allowed_for_invited_user(self, api_client, test_user):
        creator = self._make_user("+12025550213", "Creator13")
        event = self._make_invite_only_event(creator, invited_user=test_user)
        event.rsvp_enabled = True
        event.save(update_fields=["rsvp_enabled"])
        response = api_client.post(
            f"/api/community/events/{event.id}/rsvp/",
            {"status": "attending"},
            content_type="application/json",
            **auth_headers_for(test_user),
        )
        assert response.status_code == 200

    def test_calendar_feed_excludes_invite_only_for_non_invited(self, api_client):
        owner = User.objects.create_user(
            phone_number="+12025550214", password="pass123", first_name="Feed", last_name="Owner"
        )
        owner.calendar_token = secrets.token_urlsafe(32)
        owner.save(update_fields=["calendar_token"])

        creator = self._make_user("+12025550215", "Creator15")
        Event.objects.create(
            title="Private Party",
            start_datetime=timezone.now(),
            end_datetime=timezone.now(),
            visibility=PageVisibility.INVITE_ONLY,
            created_by=creator,
        )

        response = api_client.get(f"/api/community/calendar/feed/?token={owner.calendar_token}")
        assert response.status_code == 200
        assert b"Private Party" not in response.content

    def test_calendar_feed_includes_invite_only_for_invited(self, api_client):
        owner = User.objects.create_user(
            phone_number="+12025550216", password="pass123", first_name="Invited", last_name="Owner"
        )
        owner.calendar_token = secrets.token_urlsafe(32)
        owner.save(update_fields=["calendar_token"])

        creator = self._make_user("+12025550217", "Creator17")
        event = Event.objects.create(
            title="Exclusive Hangout",
            start_datetime=timezone.now(),
            end_datetime=timezone.now(),
            visibility=PageVisibility.INVITE_ONLY,
            created_by=creator,
        )
        event.invited_users.add(owner)

        response = api_client.get(f"/api/community/calendar/feed/?token={owner.calendar_token}")
        assert response.status_code == 200
        assert b"Exclusive Hangout" in response.content


@pytest.mark.django_db
class TestTextRecipients:
    """GET /events/{id}/text-recipients/ — host/co-host-only phone lists for
    the group-text action. This endpoint's gate is the ONLY thing exposing
    phones; they are not on the shared event payload."""

    def _make_user(self, phone, name):
        return User.objects.create_user(phone_number=phone, password="pass123", first_name=name)

    def _make_event(self, creator, co_host=None, invited_user=None):
        future = timezone.now() + timedelta(days=7)
        event = Event.objects.create(
            title="Group Text Event",
            start_datetime=future,
            end_datetime=future + timedelta(hours=2),
            rsvp_enabled=True,
            created_by=creator,
        )
        if co_host:
            event.co_hosts.add(co_host)
        if invited_user:
            event.invited_users.add(invited_user)
        return event

    def test_creator_gets_phones_grouped_by_status(self, api_client):

        creator = self._make_user("+12025550240", "Creator40")
        going = self._make_user("+12025550241", "Going40")
        maybe = self._make_user("+12025550242", "Maybe40")
        invited = self._make_user("+12025550243", "Invited40")
        event = self._make_event(creator, invited_user=invited)
        EventRSVP.objects.create(event=event, user=going, status=RSVPStatus.ATTENDING)
        EventRSVP.objects.create(event=event, user=maybe, status=RSVPStatus.MAYBE)

        response = api_client.get(
            f"/api/community/events/{event.id}/text-recipients/",
            **auth_headers_for(creator),
        )
        assert response.status_code == 200
        body = response.json()
        assert body["attending"] == [going.phone_number]
        assert body["maybe"] == [maybe.phone_number]
        assert body["cant_go"] == []
        assert body["invited"] == [invited.phone_number]

    def test_requester_excluded_from_every_group(self, api_client):
        creator = self._make_user("+12025550256", "Creator56")
        co_host = self._make_user("+12025550257", "CoHost57")
        going = self._make_user("+12025550258", "Going58")
        event = self._make_event(creator, co_host=co_host, invited_user=co_host)
        EventRSVP.objects.create(event=event, user=co_host, status=RSVPStatus.ATTENDING)
        EventRSVP.objects.create(event=event, user=going, status=RSVPStatus.ATTENDING)

        body = api_client.get(
            f"/api/community/events/{event.id}/text-recipients/",
            **auth_headers_for(co_host),
        ).json()
        assert body["attending"] == [going.phone_number]
        assert body["invited"] == []
        assert body["co_hosts"] == [creator.phone_number]

    def test_co_host_can_fetch(self, api_client):
        creator = self._make_user("+12025550244", "Creator44")
        co_host = self._make_user("+12025550245", "CoHost44")
        event = self._make_event(creator, co_host=co_host)

        response = api_client.get(
            f"/api/community/events/{event.id}/text-recipients/",
            **auth_headers_for(co_host),
        )
        assert response.status_code == 200

    def test_co_hosts_returned_without_rsvp_and_exclude_requester(self, api_client):
        creator = self._make_user("+12025550250", "Creator50")
        co_host = self._make_user("+12025550251", "CoHost51")
        event = self._make_event(creator, co_host=co_host)

        response = api_client.get(
            f"/api/community/events/{event.id}/text-recipients/",
            **auth_headers_for(creator),
        )
        body = response.json()
        assert body["co_hosts"] == [co_host.phone_number]
        assert body["attending"] == []

    def test_co_hosts_include_creator_when_requested_by_another_host(self, api_client):
        creator = self._make_user("+12025550252", "Creator52")
        co_host = self._make_user("+12025550253", "CoHost53")
        event = self._make_event(creator, co_host=co_host)

        response = api_client.get(
            f"/api/community/events/{event.id}/text-recipients/",
            **auth_headers_for(co_host),
        )
        assert response.json()["co_hosts"] == [creator.phone_number]

    def test_pending_co_host_invite_is_not_included(self, api_client):
        creator = self._make_user("+12025550254", "Creator54")
        pending = self._make_user("+12025550255", "Pending55")
        event = self._make_event(creator)
        EventCoHostInvite.objects.create(event=event, user=pending, invited_by=creator)

        response = api_client.get(
            f"/api/community/events/{event.id}/text-recipients/",
            **auth_headers_for(creator),
        )
        assert response.json()["co_hosts"] == []

    def test_non_host_member_gets_403(self, api_client):
        creator = self._make_user("+12025550246", "Creator46")
        member = self._make_user("+12025550247", "Member46")
        event = self._make_event(creator)

        response = api_client.get(
            f"/api/community/events/{event.id}/text-recipients/",
            **auth_headers_for(member),
        )
        assert response.status_code == 403

    def test_anonymous_gets_401(self, api_client):
        creator = self._make_user("+12025550248", "Creator48")
        event = self._make_event(creator)

        response = api_client.get(f"/api/community/events/{event.id}/text-recipients/")
        assert response.status_code in (401, 403)


@pytest.mark.django_db
class TestOfficialEventVisibility:
    """Official events are public — visible to anonymous users."""

    def _make_official_event(self, creator):
        return Event.objects.create(
            title="Official Meetup",
            start_datetime=timezone.now(),
            end_datetime=timezone.now(),
            event_type=EventType.OFFICIAL,
            created_by=creator,
        )

    def test_list_shows_official_event_to_anonymous(self, api_client, test_user):
        event = self._make_official_event(test_user)
        response = api_client.get("/api/community/events/")
        assert response.status_code == 200
        ids = [e["id"] for e in response.json()]
        assert str(event.id) in ids

    def test_get_official_event_visible_to_anonymous(self, api_client, test_user):
        event = self._make_official_event(test_user)
        response = api_client.get(f"/api/community/events/{event.id}/")
        assert response.status_code == 200
        assert response.json()["event_type"] == "official"

    def test_get_official_event_rsvp_enabled_true_for_anonymous(self, api_client, test_user):
        event = Event.objects.create(
            title="Official Meetup",
            start_datetime=timezone.now() + timedelta(days=1),
            end_datetime=timezone.now() + timedelta(days=1),
            event_type=EventType.OFFICIAL,
            visibility=PageVisibility.PUBLIC,
            rsvp_enabled=True,
            created_by=test_user,
        )
        response = api_client.get(f"/api/community/events/{event.id}/")
        assert response.status_code == 200
        assert response.json()["rsvp_enabled"] is True

    def test_create_official_event_rejects_non_public_visibility(
        self, api_client, official_event_headers
    ):
        payload = {
            "title": "Official Event",
            "description": "",
            "start_datetime": timezone.now().isoformat(),
            "event_type": "official",
            "visibility": "members_only",
        }
        response = api_client.post(
            "/api/community/events/",
            payload,
            content_type="application/json",
            **official_event_headers,
        )
        assert response.status_code == 400

    def test_update_to_official_rejects_non_public_visibility(
        self, api_client, official_event_user, official_event_headers
    ):
        event = Event.objects.create(
            title="Community Event",
            start_datetime=timezone.now(),
            end_datetime=timezone.now(),
            visibility=PageVisibility.MEMBERS_ONLY,
            created_by=official_event_user,
        )
        response = api_client.patch(
            f"/api/community/events/{event.id}/",
            {"event_type": "official"},
            content_type="application/json",
            **official_event_headers,
        )
        assert response.status_code == 400

    def test_update_official_event_rejects_visibility_change(
        self, api_client, official_event_user, official_event_headers
    ):
        event = self._make_official_event(official_event_user)
        response = api_client.patch(
            f"/api/community/events/{event.id}/",
            {"visibility": "members_only"},
            content_type="application/json",
            **official_event_headers,
        )
        assert response.status_code == 400
