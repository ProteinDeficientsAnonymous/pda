"""Archived and guidelines-paused people in the public RSVP flow."""

import pytest
from community.models import CancelReason, EventRSVP, RSVPStatus
from community.validation import Code
from django.utils import timezone
from users.models import MembershipStatus, PublicRsvpToken, User

from tests._public_rsvp_helpers import first_code, make_official_event, post
from tests._users import make_user

PHONE = "+14155550123"

ARCHIVED_WITHOUT_GUIDELINES_PAUSE = pytest.mark.parametrize(
    "before",
    [
        MembershipStatus.ACTIVE_MEMBER,
        MembershipStatus.ATTENDANCE_PAUSED,
        MembershipStatus.TENTATIVE,
        None,
    ],
)
MUST_SIGN_IN = pytest.mark.parametrize(
    "fields",
    [
        {"membership_status": MembershipStatus.ACTIVE_MEMBER},
        {"membership_status": MembershipStatus.GUIDELINES_PAUSED},
        {
            "archived_at": timezone.now(),
            "status_before_archive": MembershipStatus.GUIDELINES_PAUSED,
        },
    ],
    ids=["active", "guidelines-paused", "archived-and-guidelines-paused"],
)


def _archived(before=MembershipStatus.ACTIVE_MEMBER, **fields) -> User:
    fields = {"phone_number": PHONE, "email": "sam@example.com", **fields}
    return make_user(archived_at=timezone.now(), status_before_archive=before, **fields)


def _check_phone(api_client, event) -> str:
    response = api_client.post(
        f"/api/community/public/events/{event.id}/rsvp-phone-check/",
        {"phone_number": PHONE},
        content_type="application/json",
    )
    assert response.status_code == 200
    return response.json()["status"]


@pytest.fixture
def official_event(db):
    return make_official_event()


@pytest.mark.django_db
class TestArchivedCanRsvp:
    @ARCHIVED_WITHOUT_GUIDELINES_PAUSE
    def test_phone_check_emails_a_working_manage_link(
        self, api_client, official_event, fake_email_sender, before
    ):
        user = _archived(before)

        assert _check_phone(api_client, official_event) == "non_member"

        token = PublicRsvpToken.objects.get(user=user).token
        assert token in fake_email_sender.send.call_args.kwargs["text"]
        response = api_client.post(
            f"/api/community/public/my-rsvps/{official_event.id}/?token={token}",
            {"status": RSVPStatus.ATTENDING},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert EventRSVP.objects.get(user=user).status == RSVPStatus.ATTENDING

    @ARCHIVED_WITHOUT_GUIDELINES_PAUSE
    def test_submit_rsvps_the_existing_account_and_leaves_it_archived(
        self, api_client, official_event, fake_email_sender, before
    ):
        user = _archived(before)

        response = post(api_client, official_event)

        assert response.status_code == 200
        assert response.json()["rsvp_token"] == ""
        assert EventRSVP.objects.get(event=official_event).user_id == user.pk
        user.refresh_from_db()
        assert user.membership_status == MembershipStatus.ARCHIVED

    def test_without_an_email_on_file_they_get_the_form(
        self, api_client, official_event, fake_email_sender
    ):
        user = _archived(email="")

        assert _check_phone(api_client, official_event) == "new"
        assert post(api_client, official_event).status_code == 200
        assert EventRSVP.objects.filter(event=official_event, user=user).exists()
        fake_email_sender.send.assert_not_called()

    def test_their_email_with_another_phone_is_refused(
        self, api_client, official_event, fake_email_sender
    ):
        _archived(phone_number="+14155550777")

        response = post(api_client, official_event)

        assert response.status_code == 409
        assert first_code(response) == Code.Event.RSVP_COULD_NOT_BE_CREATED
        assert not EventRSVP.objects.exists()


@pytest.mark.django_db
class TestMustSignIn:
    @MUST_SIGN_IN
    def test_phone_check_and_submit_agree(
        self, api_client, official_event, fake_email_sender, fields
    ):
        user = make_user(phone_number=PHONE, email="sam@example.com", **fields)

        assert _check_phone(api_client, official_event) == "member"
        response = post(api_client, official_event)

        assert response.status_code == 409
        assert first_code(response) == Code.Event.MEMBER_CONTACT_MUST_SIGN_IN
        assert not EventRSVP.objects.exists()
        assert not PublicRsvpToken.objects.filter(user=user).exists()
        fake_email_sender.send.assert_not_called()


@pytest.mark.django_db
class TestGuidelinesPauseWhileArchived:
    def _pause(self, api_client, headers, user, field="guidelines_paused"):
        response = api_client.patch(
            f"/api/auth/users/{user.pk}/",
            {field: True},
            content_type="application/json",
            **headers,
        )
        assert response.status_code == 200

    def test_releases_their_public_rsvps_and_kills_their_link(
        self, api_client, official_event, manage_users_headers
    ):
        user = _archived()
        rsvp = EventRSVP.objects.create(
            event=official_event, user=user, status=RSVPStatus.ATTENDING
        )
        token = PublicRsvpToken.issue(user)
        preview = api_client.get(
            f"/api/auth/users/{user.pk}/guidelines-pause-preview/", **manage_users_headers
        )
        assert [e["id"] for e in preview.json()["events"]] == [str(official_event.id)]

        self._pause(api_client, manage_users_headers, user)

        rsvp.refresh_from_db()
        assert (rsvp.status, rsvp.cancel_reason) == (RSVPStatus.CANT_GO, CancelReason.PAUSE)
        assert PublicRsvpToken.resolve_user(token.token) is None

    def test_attendance_pause_keeps_them(self, api_client, official_event, manage_users_headers):
        user = _archived()
        rsvp = EventRSVP.objects.create(
            event=official_event, user=user, status=RSVPStatus.ATTENDING
        )

        self._pause(api_client, manage_users_headers, user, "attendance_paused")

        rsvp.refresh_from_db()
        assert rsvp.status == RSVPStatus.ATTENDING
