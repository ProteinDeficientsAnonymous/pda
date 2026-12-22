import pytest
from audit.models import AuditLogEntry

from tests._public_rsvp_helpers import make_official_event, payload, post
from tests._time import past_iso
from tests._users import make_user


@pytest.fixture
def official_event(db):
    return make_official_event()


@pytest.mark.django_db
class TestRequestValidationFailed:
    def test_malformed_public_rsvp_is_audited_against_the_event(self, api_client, official_event):
        response = post(api_client, official_event, email="not-an-email")

        assert response.status_code == 422
        entry = AuditLogEntry.objects.get(action="request_validation_failed")
        assert entry.target_id == str(official_event.id)
        assert {"code": "field_invalid", "field": "email"} in entry.details["errors"]

    def test_records_route_pattern_not_concrete_path(self, api_client, official_event):
        post(api_client, official_event, email="not-an-email")

        route = AuditLogEntry.objects.get(action="request_validation_failed").details["route"]
        assert "rsvp" in route
        assert str(official_event.id) not in route

    def test_rows_are_capped_per_client_and_route(self, api_client, official_event):
        for _ in range(8):
            post(api_client, official_event, email="not-an-email")

        assert AuditLogEntry.objects.filter(action="request_validation_failed").count() == 5

    def test_typed_values_are_not_stored(self, api_client, official_event):
        post(api_client, official_event, email="secret-typo@@example")

        entry = AuditLogEntry.objects.get(action="request_validation_failed")
        assert "secret-typo" not in str(entry.details)


@pytest.mark.django_db
class TestPublicRsvpFailedIdentity:
    def test_member_phone_names_the_account(self, api_client, official_event, test_user):
        response = post(api_client, official_event, phone_number=test_user.phone_number)

        assert response.status_code == 409
        entry = AuditLogEntry.objects.get(action="rsvp_failed")
        assert entry.details["code"] == "event.member_contact_must_sign_in"
        assert entry.details["matched_user_id"] == str(test_user.pk)
        assert "user_id" not in entry.details
        assert entry.details["phone_last4"] == test_user.phone_number[-4:]

    def test_phone_check_on_closed_event_is_audited(self, api_client):
        past_event = make_official_event(start_datetime=past_iso(days=2))

        response = api_client.post(
            f"/api/community/public/events/{past_event.id}/rsvp-phone-check/",
            {"phone_number": payload()["phone_number"]},
            content_type="application/json",
        )

        assert response.status_code == 400
        entry = AuditLogEntry.objects.get(action="rsvp_failed")
        assert entry.target_id == str(past_event.id)
        assert entry.details["phone_last4"] == payload()["phone_number"][-4:]
        assert "matched_user_id" not in entry.details


@pytest.mark.django_db
def test_rejected_onboarding_is_audited(
    api_client, needs_onboarding_user, needs_onboarding_auth_headers
):
    taken = make_user(email="taken@example.com")
    response = api_client.post(
        "/api/auth/complete-onboarding/",
        data={"new_password": "abcd1234ABCD!", "first_name": "Newby", "email": taken.email},
        content_type="application/json",
        **needs_onboarding_auth_headers,
    )

    assert response.status_code == 409
    entry = AuditLogEntry.objects.get(action="onboarding_failed")
    assert entry.target_id == str(needs_onboarding_user.pk)
    assert entry.details == {"code": "email.already_exists", "field": "email"}
