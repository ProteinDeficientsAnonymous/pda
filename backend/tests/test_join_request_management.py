"""Tests for join request management (list, approve, reject)."""

import uuid

import pytest
from community.join_requests import manage
from community.join_requests.clubs_question import CLUBS_QUESTION_ID
from community.models import (
    JoinFormQuestion,
    JoinFormQuestionType,
    JoinRequest,
    JoinRequestEvent,
    JoinRequestStatus,
)
from community.validation import Code
from django.utils import timezone
from users.models import User

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for
from tests._whatsapp import list_in_whatsapp


@pytest.mark.django_db
class TestJoinRequestManagement:
    def test_list_requires_permission(self, api_client, auth_headers):
        response = api_client.get("/api/community/join-requests/", **auth_headers)
        assert response.status_code == 403

    def test_list_unauthenticated(self, api_client):
        response = api_client.get("/api/community/join-requests/")
        assert response.status_code == 401

    def test_list_success(self, api_client, vettor_headers, sample_join_request):
        response = api_client.get("/api/community/join-requests/", **vettor_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 1
        assert data[0]["full_name"] == "Sprout Seedling"
        assert data[0]["status"] == JoinRequestStatus.PENDING

    def test_list_includes_email(self, api_client, vettor_headers, db):
        JoinRequest.objects.create(
            first_name="Fern",
            last_name="Frond",
            phone_number="+16505559999",
            email="fern@example.com",
        )
        response = api_client.get("/api/community/join-requests/", **vettor_headers)
        assert response.status_code == 200
        data = response.json()
        assert data[0]["email"] == "fern@example.com"

    def test_admin_can_access_list(self, api_client, db):
        admin = User.objects.create_superuser(
            phone_number="+12025550001",
            password="adminpass123",
            first_name="Admin",
            last_name="User",
        )
        admin_headers = auth_headers_for(admin)
        response = api_client.get("/api/community/join-requests/", **admin_headers)
        assert response.status_code == 200

    def test_approve_success(self, api_client, vettor_headers, sample_join_request):
        list_in_whatsapp(sample_join_request)
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == JoinRequestStatus.APPROVED
        assert data["id"] == str(sample_join_request.id)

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

    def test_approve_creates_user(self, api_client, vettor_headers, sample_join_request):
        list_in_whatsapp(sample_join_request)
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["magic_link_token"] is not None
        assert len(data["magic_link_token"]) == 36  # UUID format
        user = User.objects.get(phone_number=sample_join_request.phone_number)
        assert user.full_name == "Sprout Seedling"
        assert user.needs_onboarding is True
        assert user.roles.filter(name="member").exists()

    def test_reject_success(self, api_client, vettor_headers, sample_join_request):
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.REJECT},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 200
        assert response.json()["status"] == JoinRequestStatus.REJECTED

    def test_approve_persists_status(self, api_client, vettor_headers, sample_join_request):
        list_in_whatsapp(sample_join_request)
        api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        sample_join_request.refresh_from_db()
        assert sample_join_request.status == JoinRequestStatus.APPROVED

    @pytest.mark.parametrize(
        ("legacy_status", "expected"),
        [
            (JoinRequestStatus.APPROVED, JoinRequestStatus.APPROVED),
            (JoinRequestStatus.REJECTED, JoinRequestStatus.REJECTED),
            (JoinRequestStatus.TENTATIVE, JoinRequestStatus.TENTATIVE),
        ],
    )
    def test_legacy_status_payload_maps_to_event(
        self, api_client, vettor_headers, sample_join_request, legacy_status, expected
    ):
        if expected == JoinRequestStatus.APPROVED:
            list_in_whatsapp(sample_join_request)
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"status": legacy_status},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 200
        sample_join_request.refresh_from_db()
        assert sample_join_request.status == expected

    def test_missing_event_and_status_rejected(
        self, api_client, vettor_headers, sample_join_request
    ):
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 400
        assert_error_code(response, Code.JoinRequest.INVALID_STATUS)

    def test_invalid_status_rejected(self, api_client, vettor_headers, sample_join_request):
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestStatus.PENDING},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 400

    def test_requires_permission(self, api_client, auth_headers, sample_join_request):
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 403

    def test_unauthenticated_rejected(self, api_client, sample_join_request):
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
        )
        assert response.status_code == 401

    def test_not_found(self, api_client, vettor_headers):
        response = api_client.patch(
            f"/api/community/join-requests/{uuid.uuid4()}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 404

    def test_approve_already_approved_fails(self, api_client, vettor_headers, sample_join_request):
        list_in_whatsapp(sample_join_request)
        api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 400
        assert_error_code(response, Code.JoinRequest.ALREADY_DECIDED)

    def test_approve_locks_row_for_update(
        self, api_client, vettor_headers, sample_join_request, monkeypatch
    ):
        # The already-decided guard only closes the concurrent-approval race if
        # the row is locked before the check. Assert select_for_update() is used.

        original = JoinRequest.objects.select_for_update
        called = False

        def spy(*args, **kwargs):
            nonlocal called
            called = True
            return original(*args, **kwargs)

        monkeypatch.setattr(manage.JoinRequest.objects, "select_for_update", spy)
        list_in_whatsapp(sample_join_request)
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 200
        assert called

    def test_reject_after_reject_fails(self, api_client, vettor_headers, sample_join_request):
        api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.REJECT},
            content_type="application/json",
            **vettor_headers,
        )
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 400
        assert_error_code(response, Code.JoinRequest.ALREADY_DECIDED)

    def test_approve_records_actor_and_timestamp(
        self, api_client, vettor_headers, vettor_user, sample_join_request
    ):
        list_in_whatsapp(sample_join_request)
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 200
        sample_join_request.refresh_from_db()
        assert sample_join_request.status_changed_by == vettor_user
        assert sample_join_request.status_changed_at is not None

    def test_reject_records_actor_and_timestamp(
        self, api_client, vettor_headers, vettor_user, sample_join_request
    ):
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.REJECT},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 200
        sample_join_request.refresh_from_db()
        assert sample_join_request.status_changed_by == vettor_user
        assert sample_join_request.status_changed_at is not None

    def test_approve_creates_user_with_member_role(
        self, api_client, vettor_headers, sample_join_request, db
    ):
        list_in_whatsapp(sample_join_request)
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 200
        assert response.json()["magic_link_token"] is not None
        user = User.objects.get(phone_number=sample_join_request.phone_number)
        assert user.needs_onboarding is True

    def test_approve_duplicate_phone_skips_user_creation(
        self, api_client, vettor_headers, sample_join_request, test_user, db
    ):
        sample_join_request.phone_number = test_user.phone_number
        sample_join_request.save()
        list_in_whatsapp(sample_join_request)
        response = api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 200
        assert response.json()["magic_link_token"] is None

    def test_list_flags_previously_archived(self, api_client, vettor_headers, db):
        archived = User.objects.create_user(
            phone_number="+12025550150", first_name="Comeback", last_name="Kid"
        )
        archived.archived_at = timezone.now()
        archived.save(update_fields=["archived_at"])
        jr = JoinRequest.objects.create(
            first_name="Comeback",
            last_name="Kid",
            phone_number="+12025550150",
            status=JoinRequestStatus.PENDING,
        )

        response = api_client.get("/api/community/join-requests/", **vettor_headers)
        assert response.status_code == 200
        items = {r["id"]: r for r in response.json()}
        assert items[str(jr.id)]["previously_archived"] is True

    def test_approve_archived_user_unarchives_and_issues_magic_link(
        self, api_client, vettor_headers, db
    ):
        archived = User.objects.create_user(phone_number="+12025550151", first_name="Phoenix")
        archived.archived_at = timezone.now()
        archived.needs_onboarding = False
        archived.save(update_fields=["archived_at", "needs_onboarding"])

        jr = JoinRequest.objects.create(
            first_name="Phoenix",
            phone_number="+12025550151",
            status=JoinRequestStatus.PENDING,
        )
        list_in_whatsapp(jr)
        response = api_client.patch(
            f"/api/community/join-requests/{jr.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert response.status_code == 200
        assert response.json()["magic_link_token"] is not None
        archived.refresh_from_db()
        assert archived.archived_at is None
        assert archived.needs_onboarding is True


@pytest.mark.django_db
class TestApprovalEmail:
    def test_approval_copies_email_to_new_user(self, api_client, vettor_headers):
        jr = JoinRequest.objects.create(
            first_name="Applicant",
            phone_number="+12025550101",
            email="applicant@example.com",
            status=JoinRequestStatus.PENDING,
        )
        list_in_whatsapp(jr)
        resp = api_client.patch(
            f"/api/community/join-requests/{jr.id}/",
            data={"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert resp.status_code == 200, resp.content
        user = User.objects.get(phone_number="+12025550101")
        assert user.email == "applicant@example.com"

    def test_approval_conflict_when_email_taken(self, api_client, vettor_headers):
        User.objects.create_user(
            phone_number="+12025550199", first_name="other", email="taken@example.com"
        )
        jr = JoinRequest.objects.create(
            first_name="Applicant",
            phone_number="+12025550101",
            email="taken@example.com",
            status=JoinRequestStatus.PENDING,
        )
        list_in_whatsapp(jr)
        resp = api_client.patch(
            f"/api/community/join-requests/{jr.id}/",
            data={"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert resp.status_code == 409
        assert resp.json()["detail"][0]["code"] == "email.already_exists"


@pytest.mark.django_db
class TestApprovalCarriesConsent:
    def test_new_user_inherits_join_request_consent(self, api_client, vettor_headers):
        jr = JoinRequest.objects.create(
            first_name="Consenter",
            phone_number="+12025550701",
            email="consenter@example.com",
            sms_consent_at=timezone.now(),
            guidelines_consent_at=timezone.now(),
        )
        list_in_whatsapp(jr)
        resp = api_client.patch(
            f"/api/community/join-requests/{jr.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert resp.status_code == 200, resp.content
        user = User.objects.get(phone_number="+12025550701")
        assert user.guidelines_consent_at is not None
        assert user.sms_consent_at is not None

    def test_unarchived_user_inherits_join_request_consent(self, api_client, vettor_headers):
        archived = User.objects.create_user(
            phone_number="+12025550702",
            first_name="Old",
            last_name="Member",
        )
        archived.archived_at = timezone.now()
        archived.guidelines_consent_at = None
        archived.sms_consent_at = None
        archived.save(update_fields=["archived_at", "guidelines_consent_at", "sms_consent_at"])

        jr = JoinRequest.objects.create(
            first_name="Old",
            last_name="Member",
            phone_number="+12025550702",
            email="oldmember@example.com",
            sms_consent_at=timezone.now(),
            guidelines_consent_at=timezone.now(),
        )
        list_in_whatsapp(jr)
        resp = api_client.patch(
            f"/api/community/join-requests/{jr.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        assert resp.status_code == 200, resp.content

        archived.refresh_from_db()
        assert archived.archived_at is None
        assert archived.guidelines_consent_at is not None
        assert archived.sms_consent_at is not None


@pytest.mark.django_db
def test_join_form_lists_questions_as_editable(api_client):
    q = JoinFormQuestion.objects.create(
        label="pick one",
        field_type=JoinFormQuestionType.SELECT,
        options=["a", "b"],
        required=True,
        display_order=99,
    )

    response = api_client.get("/api/community/join-form/")

    assert response.status_code == 200
    listed = next(item for item in response.json() if item["id"] == str(q.id))
    assert listed == {
        "id": str(q.id),
        "label": "pick one",
        "field_type": "select",
        "options": ["a", "b"],
        "required": True,
        "display_order": 99,
        "managed": False,
    }


@pytest.mark.django_db
def test_list_answers_follow_join_form_order(api_client, vettor_headers):
    JoinFormQuestion.objects.all().delete()
    first = JoinFormQuestion.objects.create(label="first", display_order=0)
    second = JoinFormQuestion.objects.create(label="second", display_order=1)
    JoinRequest.objects.create(
        first_name="Sprout",
        phone_number="+16505557777",
        custom_answers={
            CLUBS_QUESTION_ID: {"label": "clubs", "answer": ["book club"]},
            "deleted-question": {"label": "old", "answer": "x"},
            str(second.id): {"label": "second", "answer": "b"},
            str(first.id): {"label": "first", "answer": "a"},
        },
    )

    response = api_client.get("/api/community/join-requests/", **vettor_headers)

    labels = [a["label"] for a in response.json()[0]["answers"]]
    assert labels == ["first", "second", "clubs", "old"]
