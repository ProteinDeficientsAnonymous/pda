import pytest
from audit.models import AuditLogEntry

from tests._public_rsvp_helpers import make_official_event, make_public_rsvper

LOGIN_CHECK_URL = "/api/community/check-phone/"


def rsvp_check_url(event):
    return f"/api/community/public/events/{event.id}/rsvp-phone-check/"


@pytest.fixture
def post(api_client, django_capture_on_commit_callbacks):
    def run(url, phone_number):
        with django_capture_on_commit_callbacks(execute=True):
            return api_client.post(
                url, {"phone_number": phone_number}, content_type="application/json"
            )

    return run


@pytest.fixture
def official_event(db):
    return make_official_event()


@pytest.mark.django_db
class TestPublicRsvpPhoneCheckAudit:
    def test_member_match_records_user_and_status(self, post, official_event, test_user):
        post(rsvp_check_url(official_event), test_user.phone_number)

        entry = AuditLogEntry.objects.get(action="public_rsvp_phone_checked")
        assert entry.target_id == str(official_event.id)
        assert entry.details["result"] == "member"
        assert entry.details["matched_user_id"] == str(test_user.pk)
        assert entry.details["membership_status"] == test_user.membership_status
        assert entry.details["phone_last4"] == test_user.phone_number[-4:]

    def test_non_member_match_records_user(self, post, official_event):
        guest = make_public_rsvper("+14155550199", "guest@example.com")

        post(rsvp_check_url(official_event), "+14155550199")

        entry = AuditLogEntry.objects.get(action="public_rsvp_phone_checked")
        assert entry.details["result"] == "non_member"
        assert entry.details["matched_user_id"] == str(guest.pk)

    def test_unknown_number_records_last4_only(self, post, official_event):
        post(rsvp_check_url(official_event), "+14155550123")

        entry = AuditLogEntry.objects.get(action="public_rsvp_phone_checked")
        assert entry.details == {"result": "new", "phone_last4": "0123"}

    def test_invalid_number_is_flagged(self, post, official_event):
        post(rsvp_check_url(official_event), "12")

        entry = AuditLogEntry.objects.get(action="public_rsvp_phone_checked")
        assert entry.details["result"] == "new"
        assert entry.details["invalid_phone"] is True


@pytest.mark.django_db
class TestLoginPhoneCheckAudit:
    def test_member_match_records_user(self, post, test_user):
        post(LOGIN_CHECK_URL, test_user.phone_number)

        entry = AuditLogEntry.objects.get(action="login_phone_checked")
        assert entry.details["result"] == "member"
        assert entry.details["matched_user_id"] == str(test_user.pk)

    def test_non_member_match_is_unknown_but_names_user(self, post):
        guest = make_public_rsvper("+14155550199", "guest@example.com")

        post(LOGIN_CHECK_URL, "+14155550199")

        entry = AuditLogEntry.objects.get(action="login_phone_checked")
        assert entry.details["result"] == "unknown"
        assert entry.details["matched_user_id"] == str(guest.pk)

    def test_unknown_number_records_last4_only(self, post):
        post(LOGIN_CHECK_URL, "+14155550123")

        entry = AuditLogEntry.objects.get(action="login_phone_checked")
        assert entry.details == {"result": "unknown", "phone_last4": "0123"}


@pytest.mark.django_db
def test_rate_limited_request_is_audited_against_the_event(post, official_event):
    url = rsvp_check_url(official_event)
    for _ in range(20):
        post(url, "+14155550123")

    response = post(url, "+14155550123")
    post(url, "+14155550123")

    assert response.status_code == 429
    entry = AuditLogEntry.objects.get(action="rate_limited")
    assert entry.target_id == str(official_event.id)
    assert entry.details == {"endpoint": "check_public_rsvp_phone"}
