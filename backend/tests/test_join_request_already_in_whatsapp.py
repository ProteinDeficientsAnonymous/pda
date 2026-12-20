import pytest
from community.models import JoinRequest, JoinRequestStatus, WhatsAppGroupNumber
from users.models import User

from tests._asserts import assert_error_code

URL = "/api/community/join-requests/"
PHONE = "+16505551234"


def _decide(api_client, headers, jr, event):
    return api_client.patch(
        f"{URL}{jr.id}/", {"event": event}, content_type="application/json", **headers
    )


def _listed(api_client, headers):
    return api_client.get(URL, **headers).json()[0]


@pytest.mark.django_db
class TestAlreadyInWhatsapp:
    def test_flagged_from_group_table(self, api_client, vettor_headers, sample_join_request):
        WhatsAppGroupNumber.objects.create(phone_number=PHONE)
        assert _listed(api_client, vettor_headers)["already_in_whatsapp"] is True

    def test_user_flag_alone_does_not_flag(self, api_client, vettor_headers, sample_join_request):
        User.objects.create_user(phone_number=PHONE, password="x", has_joined_whatsapp=True)
        assert _listed(api_client, vettor_headers)["already_in_whatsapp"] is False

    def test_not_flagged_otherwise(self, api_client, vettor_headers, sample_join_request):
        assert _listed(api_client, vettor_headers)["already_in_whatsapp"] is False

    def test_tentative_rejected_when_in_group(
        self, api_client, vettor_headers, sample_join_request
    ):
        WhatsAppGroupNumber.objects.create(phone_number=PHONE)
        response = _decide(api_client, vettor_headers, sample_join_request, "mark_tentative")
        assert_error_code(response, "join_request.already_in_whatsapp")
        sample_join_request.refresh_from_db()
        assert sample_join_request.status == JoinRequestStatus.PENDING

    def test_tentative_allowed_otherwise(self, api_client, vettor_headers, sample_join_request):
        response = _decide(api_client, vettor_headers, sample_join_request, "mark_tentative")
        assert response.status_code == 200

    def test_approve_still_allowed_and_drops_row(
        self, api_client, vettor_headers, sample_join_request
    ):
        WhatsAppGroupNumber.objects.create(phone_number=PHONE)
        response = _decide(api_client, vettor_headers, sample_join_request, "approve")
        assert response.status_code == 200
        assert not WhatsAppGroupNumber.objects.filter(phone_number=PHONE).exists()
        assert JoinRequest.objects.get(id=sample_join_request.id).status == "approved"
        assert User.objects.get(phone_number=PHONE).has_joined_whatsapp

    def test_approve_refused_when_not_in_group(
        self, api_client, vettor_headers, sample_join_request
    ):
        response = _decide(api_client, vettor_headers, sample_join_request, "approve")
        assert_error_code(response, "join_request.not_in_whatsapp")
        assert response.status_code == 409
        sample_join_request.refresh_from_db()
        assert sample_join_request.status == JoinRequestStatus.PENDING
        assert not User.objects.filter(phone_number=PHONE).exists()

    def test_tentative_still_approvable_by_hand(
        self, api_client, vettor_headers, sample_join_request
    ):
        _decide(api_client, vettor_headers, sample_join_request, "mark_tentative")
        response = _decide(api_client, vettor_headers, sample_join_request, "approve")
        assert response.status_code == 200
        sample_join_request.refresh_from_db()
        assert sample_join_request.status == JoinRequestStatus.APPROVED
