import pytest
from community.events.read_visibility import enforce_event_read_visibility
from community.models import (
    CoHostInviteStatus,
    EventCoHostInvite,
    EventComment,
    EventRSVP,
    PageVisibility,
    RSVPStatus,
)
from community.validation import ValidationException
from django.utils import timezone
from users.models import MembershipStatus, PublicRsvpToken
from users.permissions import PermissionKey
from users.roles import Role

from tests._public_rsvp_helpers import make_official_event, post
from tests._users import grant, make_user

PHONE = "+14155550123"
ANSWERS = {"q1": {"label": "allergies?", "answer": "peanuts"}}

HOST_ACCESS = pytest.mark.parametrize("access", ["creator", "co_host", "manager"])


def _host(access, **fields):
    """An event and its archived host, holding on to exactly one kind of host access."""
    host = make_user(
        phone_number=PHONE,
        archived_at=timezone.now(),
        status_before_archive=MembershipStatus.ACTIVE_MEMBER,
        **fields,
    )
    event = make_official_event(created_by=host if access == "creator" else make_user())
    event.co_hosts.clear()
    if access == "co_host":
        event.co_hosts.add(host)
    if access == "manager":
        grant(host, PermissionKey.MANAGE_EVENTS)

    guest = make_user(first_name="Guest", last_name="Hidden", hide_last_name=True)
    EventRSVP.objects.create(
        event=event,
        user=guest,
        status=RSVPStatus.ATTENDING,
        questionnaire_responses=ANSWERS,
        paid_confirmed_at=timezone.now(),
    )
    event.invited_users.add(make_user(first_name="Invitee"))
    EventCoHostInvite.objects.create(
        event=event, user=make_user(), invited_by=guest, status=CoHostInviteStatus.PENDING
    )
    return event, host


def _rsvp_and_token(event, host) -> str:
    EventRSVP.objects.create(event=event, user=host, status=RSVPStatus.ATTENDING)
    return PublicRsvpToken.issue(host).token


def _assert_guest_view(body, host):
    others = [g for g in body["guests"] if g["user_id"] != str(host.pk)]
    assert [g["questionnaire_responses"] for g in others] == [{}]
    assert [g["phone"] for g in others] == [None]
    assert [g["paid_confirmed"] for g in others] == [False]
    assert [g.get("full_name") or "" for g in others] == [""]
    assert body["invited_user_names"] == []
    assert body["invited_user_ids"] == []


@HOST_ACCESS
@pytest.mark.django_db
class TestArchivedHostSeesOnlyTheGuestView:
    def test_public_submit(self, api_client, fake_email_sender, access):
        event, _ = _host(access, email="")

        response = post(api_client, event)

        assert response.status_code == 200, response.content
        body = response.json()["event"]
        assert body["guests"] == []
        assert body["invited_user_names"] == []
        assert body["pending_cohost_invites"] == []

    def test_my_rsvps(self, api_client, access):
        event, host = _host(access)
        token = _rsvp_and_token(event, host)

        response = api_client.get("/api/community/public/my-rsvps/", {"token": token})

        assert response.status_code == 200, response.content
        _assert_guest_view(response.json()["rsvps"][0]["event"], host)

    def test_my_rsvp_update(self, api_client, fake_email_sender, access):
        event, host = _host(access)
        token = _rsvp_and_token(event, host)

        response = api_client.post(
            f"/api/community/public/my-rsvps/{event.id}/?token={token}",
            {"status": RSVPStatus.MAYBE},
            content_type="application/json",
        )

        assert response.status_code == 200, response.content
        _assert_guest_view(response.json()["event"], host)

    @pytest.mark.parametrize("path", ["", "guests/"])
    def test_event_detail(self, api_client, access, path):
        event, host = _host(access)
        token = _rsvp_and_token(event, host)

        response = api_client.get(f"/api/community/events/{event.id}/{path}", {"token": token})

        assert response.status_code == 200, response.content
        _assert_guest_view(response.json(), host)


@HOST_ACCESS
@pytest.mark.django_db
class TestArchivedHostComments:
    def test_reading_needs_an_rsvp(self, api_client, access):
        event, host = _host(access)
        token = PublicRsvpToken.issue(host).token

        response = api_client.get(f"/api/community/events/{event.id}/comments/", {"token": token})

        assert response.status_code == 200, response.content
        assert response.json()["can_post"] is False

    def test_cannot_delete_someone_elses(self, api_client, access):
        event, host = _host(access)
        token = _rsvp_and_token(event, host)
        comment = EventComment.objects.create(event=event, author=make_user(), body="hi")
        url = f"/api/community/events/{event.id}/comments/"

        listed = api_client.get(url, {"token": token}).json()["items"]
        response = api_client.delete(f"{url}{comment.id}/?token={token}")

        assert [c["can_delete"] for c in listed] == [False]
        assert response.status_code == 403
        comment.refresh_from_db()
        assert comment.deleted_at is None


@pytest.mark.django_db
def test_archived_invitee_is_not_offered_a_cohost_invite(api_client):
    event, invitee = _host("none")
    EventCoHostInvite.objects.create(
        event=event, user=invitee, invited_by=make_user(), status=CoHostInviteStatus.PENDING
    )
    token = _rsvp_and_token(event, invitee)

    response = api_client.get(f"/api/community/events/{event.id}/", {"token": token})

    assert response.json()["my_pending_cohost_invite_id"] is None


@pytest.mark.parametrize("access", ["creator", "co_host", "manager", "pending_cohost"])
@pytest.mark.django_db
def test_archived_host_cannot_read_an_invite_only_event(access):
    event, host = _host(access)
    if access == "pending_cohost":
        EventCoHostInvite.objects.create(
            event=event, user=host, invited_by=make_user(), status=CoHostInviteStatus.PENDING
        )
    event.visibility = PageVisibility.INVITE_ONLY
    event.save(update_fields=["visibility"])

    with pytest.raises(ValidationException):
        enforce_event_read_visibility(event, host)


@pytest.mark.django_db
def test_archived_admin_does_not_see_hidden_last_names(api_client):
    event, admin = _host("none")
    admin.roles.add(Role.objects.get(name="admin", is_default=True))
    token = _rsvp_and_token(event, admin)

    response = api_client.get(f"/api/community/events/{event.id}/", {"token": token})

    names = [g["name"] for g in response.json()["guests"] if g["user_id"] != str(admin.pk)]
    assert names == ["Guest"]
