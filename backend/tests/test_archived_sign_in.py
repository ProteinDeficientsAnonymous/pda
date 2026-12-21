import pytest
from community.models import JoinRequest, JoinRequestEvent
from community.validation import Code
from django.utils import timezone
from users.models import MagicLoginToken, MembershipStatus

from tests._asserts import assert_error_code
from tests._users import make_user
from tests._whatsapp import list_in_whatsapp

pytestmark = pytest.mark.django_db

PHONE = "+16505551234"
PASSWORD = "Testpass123!"

ARCHIVED_FROM = pytest.mark.parametrize(
    ("before", "code", "phone_status"),
    [
        (MembershipStatus.ACTIVE_MEMBER, Code.Auth.ACCOUNT_ARCHIVED, "unknown"),
        (MembershipStatus.ATTENDANCE_PAUSED, Code.Auth.ACCOUNT_ARCHIVED, "unknown"),
        (MembershipStatus.GUIDELINES_PAUSED, Code.Auth.ACCOUNT_GUIDELINES_PAUSED, "member"),
    ],
)


def _archived(before=MembershipStatus.ACTIVE_MEMBER):
    return make_user(
        phone_number=PHONE,
        password=PASSWORD,
        archived_at=timezone.now(),
        status_before_archive=before,
    )


@ARCHIVED_FROM
def test_sign_in_answer_matches_what_they_were_archived_from(
    api_client, before, code, phone_status
):
    magic = MagicLoginToken.create_for_user(_archived(before))

    phone = api_client.post(
        "/api/community/check-phone/", {"phone_number": PHONE}, content_type="application/json"
    )
    password = api_client.post(
        "/api/auth/login/",
        {"phone_number": PHONE, "password": PASSWORD},
        content_type="application/json",
    )
    link = api_client.get(f"/api/auth/magic-login/{magic.token}/")

    assert phone.json()["status"] == phone_status
    for response in (password, link):
        assert response.status_code == 403
        assert_error_code(response, code)


def test_join_form_then_approval_restores_the_account(api_client, why_join_id, vettor_headers):
    member = _archived()
    submitted = api_client.post(
        "/api/community/join-request/",
        {
            "first_name": "Coming",
            "last_name": "Back",
            "phone_number": PHONE,
            "email": "comingback@example.com",
            "answers": {why_join_id: "i want to return"},
            "sms_consent": True,
            "guidelines_consent": True,
        },
        content_type="application/json",
    )
    assert submitted.status_code == 201
    join_request = JoinRequest.objects.get(phone_number=PHONE)
    list_in_whatsapp(join_request)

    approved = api_client.patch(
        f"/api/community/join-requests/{join_request.id}/",
        {"event": JoinRequestEvent.APPROVE},
        content_type="application/json",
        **vettor_headers,
    )

    assert approved.status_code == 200
    member.refresh_from_db()
    assert member.membership_status == MembershipStatus.ACTIVE_MEMBER
    assert member.archived_at is None
    login = api_client.get(f"/api/auth/magic-login/{approved.json()['magic_link_token']}/")
    assert login.status_code == 200
