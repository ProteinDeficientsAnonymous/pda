from datetime import timedelta

import pytest
from community.models import Event, EventCoHostInvite, EventRSVP, RSVPStatus
from django.utils import timezone
from users.models import User

from tests._auth import auth_headers_for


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
