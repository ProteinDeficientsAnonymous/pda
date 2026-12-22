"""Tests for email validation on join request submission."""

import pytest
from community.join_requests.submit import send_join_request_email
from community.models import JoinFormQuestion, JoinRequest, JoinRequestEvent
from community.shared import flatten_to_single_line
from community.validation import Code
from django.core import mail
from users.models import User

from tests._asserts import assert_error_code
from tests._whatsapp import list_in_whatsapp


@pytest.fixture
def why_join_id(db):
    q = JoinFormQuestion.objects.filter(required=True).first()
    return str(q.id) if q else ""


@pytest.mark.django_db
class TestJoinRequestEmail:
    def test_missing_email_rejected(self, api_client):
        resp = api_client.post(
            "/api/community/join-request/",
            data={
                "first_name": "Test",
                "last_name": "",
                "phone_number": "+12025550101",
                "answers": {},
                "sms_consent": True,
                "guidelines_consent": True,
            },
            content_type="application/json",
        )
        assert resp.status_code == 422

    def test_malformed_email_rejected(self, api_client):
        resp = api_client.post(
            "/api/community/join-request/",
            data={
                "first_name": "Test",
                "last_name": "",
                "phone_number": "+12025550101",
                "answers": {},
                "sms_consent": True,
                "guidelines_consent": True,
                "email": "not-an-email",
            },
            content_type="application/json",
        )
        assert resp.status_code == 422

    def test_valid_email_persisted_lowercased(self, api_client, why_join_id):
        resp = api_client.post(
            "/api/community/join-request/",
            data={
                "first_name": "Test",
                "last_name": "Person",
                "phone_number": "+12025550101",
                "answers": {why_join_id: "Collective liberation."},
                "sms_consent": True,
                "guidelines_consent": True,
                "email": "Foo@Example.com",
            },
            content_type="application/json",
        )
        assert resp.status_code == 201, resp.content
        jr = JoinRequest.objects.get(phone_number="+12025550101")
        assert jr.email == "foo@example.com"


class TestVettingEmailHeaderInjection:
    """Issue 457 — CR/LF in interpolated values must not forge email headers."""

    def test_flatten_to_single_line_collapses_crlf(self):
        out = flatten_to_single_line("Eve\r\nBcc: victim@example.com")
        assert "\n" not in out
        assert "\r" not in out
        assert out == "Eve Bcc: victim@example.com"

    @pytest.mark.django_db
    def test_vetting_email_subject_is_single_line(self, settings):
        settings.VETTING_EMAIL = "vetting@example.com"
        mail.outbox = []

        send_join_request_email(
            full_name="Mallory\r\nSubject: spoofed",
            phone="+12025550101",
            custom_answers={},
        )
        assert len(mail.outbox) == 1
        subject = mail.outbox[0].subject
        assert "\n" not in subject
        assert "\r" not in subject


@pytest.mark.django_db
class TestApprovalWithoutEmail:
    def test_approve_without_an_email_is_refused(
        self, api_client, vettor_headers, sample_join_request
    ):
        type(sample_join_request).objects.update(email="")
        list_in_whatsapp(sample_join_request)
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert_error_code(response, Code.Email.REQUIRED)
        assert not User.objects.filter(phone_number=sample_join_request.phone_number).exists()
