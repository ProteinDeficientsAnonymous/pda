from datetime import timedelta

import pytest
from community.models import (
    CoHostInviteStatus,
    Event,
    EventCoHostInvite,
    EventRSVP,
    PageVisibility,
    RSVPStatus,
)
from django.utils import timezone

from tests._auth import auth_headers_for
from tests._time import future_iso
from tests._users import make_user


@pytest.fixture
def party(db):
    creator = make_user(first_name="Creator")
    return Event.objects.create(
        title="Secret Supper",
        start_datetime=future_iso(days=5),
        created_by=creator,
        visibility=PageVisibility.INVITE_ONLY,
    )


def _cohost_invite(event, status):
    viewer = make_user(first_name="Cohostee")
    EventCoHostInvite.objects.create(
        event=event, user=viewer, invited_by=event.created_by, status=status
    )
    return viewer


def _guest(event, status):
    viewer = make_user(first_name="Guest")
    EventRSVP.objects.create(event=event, user=viewer, status=status)
    return viewer


def _sees(api_client, viewer, event) -> tuple[bool, bool, bool]:
    headers = auth_headers_for(viewer)
    detail = api_client.get(f"/api/community/events/{event.id}/", **headers).status_code
    listed = api_client.get("/api/community/events/", **headers).json()
    viewer.calendar_token = f"feed-{viewer.pk}"
    viewer.save(update_fields=["calendar_token"])
    feed = api_client.get(f"/api/community/calendar/feed/?token={viewer.calendar_token}")
    return (
        detail == 200,
        str(event.id) in [e["id"] for e in listed],
        event.title in feed.content.decode(),
    )


@pytest.mark.django_db
class TestInviteOnlyGuestAccess:
    def test_pending_cohost_invitee_sees_event(self, api_client, party):
        viewer = _cohost_invite(party, CoHostInviteStatus.PENDING)
        assert _sees(api_client, viewer, party) == (True, True, True)

    def test_pending_cohost_invitee_loses_past_event(self, api_client, party):
        viewer = _cohost_invite(party, CoHostInviteStatus.PENDING)
        Event.objects.filter(pk=party.pk).update(start_datetime=timezone.now() - timedelta(days=2))
        assert _sees(api_client, viewer, party) == (False, False, False)

    def test_declined_cohost_invitee_does_not(self, api_client, party):
        viewer = _cohost_invite(party, CoHostInviteStatus.DECLINED)
        assert _sees(api_client, viewer, party) == (False, False, False)

    @pytest.mark.parametrize(
        "status",
        [RSVPStatus.ATTENDING, RSVPStatus.MAYBE, RSVPStatus.CANT_GO, RSVPStatus.WAITLISTED],
    )
    def test_guest_with_rsvp_sees_event(self, api_client, party, status):
        viewer = _guest(party, status)
        assert _sees(api_client, viewer, party) == (True, True, True)

    def test_removed_guest_does_not(self, api_client, party):
        viewer = _guest(party, RSVPStatus.REMOVED)
        assert _sees(api_client, viewer, party) == (False, False, False)
