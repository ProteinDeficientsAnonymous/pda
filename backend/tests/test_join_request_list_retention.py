from datetime import timedelta

import pytest
from community.models import JoinRequest, JoinRequestEvent, JoinRequestStatus
from django.utils import timezone
from users.models import User

from tests._whatsapp import list_in_whatsapp

_STATUS_TO_EVENT = {
    JoinRequestStatus.TENTATIVE: JoinRequestEvent.MARK_TENTATIVE,
    JoinRequestStatus.APPROVED: JoinRequestEvent.APPROVE,
    JoinRequestStatus.REJECTED: JoinRequestEvent.REJECT,
}


@pytest.mark.django_db
class TestJoinRequestListRetention:
    def test_list_excludes_approved_onboarded_user_after_grace(
        self, api_client, vettor_headers, sample_join_request
    ):
        list_in_whatsapp(sample_join_request)
        api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        user = User.objects.get(phone_number=sample_join_request.phone_number)
        user.needs_onboarding = False
        user.onboarded_at = timezone.now() - timedelta(days=8)
        user.has_joined_whatsapp = True
        user.save(update_fields=["needs_onboarding", "onboarded_at", "has_joined_whatsapp"])

        response = api_client.get("/api/community/join-requests/", **vettor_headers)
        assert response.status_code == 200
        ids = [r["id"] for r in response.json()]
        assert str(sample_join_request.id) not in ids

    def test_list_includes_approved_onboarded_within_grace(
        self, api_client, vettor_headers, sample_join_request
    ):
        list_in_whatsapp(sample_join_request)
        api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        user = User.objects.get(phone_number=sample_join_request.phone_number)
        user.needs_onboarding = False
        user.onboarded_at = timezone.now() - timedelta(days=6)
        user.save(update_fields=["needs_onboarding", "onboarded_at"])

        response = api_client.get("/api/community/join-requests/", **vettor_headers)
        assert response.status_code == 200
        items = {r["id"]: r for r in response.json()}
        assert str(sample_join_request.id) in items
        assert items[str(sample_join_request.id)]["onboarded_at"] is not None

    def test_list_excludes_legacy_onboarded_user_with_null_timestamp(
        self, api_client, vettor_headers, sample_join_request
    ):
        list_in_whatsapp(sample_join_request)
        api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        user = User.objects.get(phone_number=sample_join_request.phone_number)
        user.needs_onboarding = False
        user.onboarded_at = None
        user.has_joined_whatsapp = True
        user.save(update_fields=["needs_onboarding", "onboarded_at", "has_joined_whatsapp"])

        response = api_client.get("/api/community/join-requests/", **vettor_headers)
        assert response.status_code == 200
        ids = [r["id"] for r in response.json()]
        assert str(sample_join_request.id) not in ids

    @pytest.mark.parametrize(
        "case",
        [
            (JoinRequestStatus.APPROVED, False, True),
            (JoinRequestStatus.TENTATIVE, False, True),
            (JoinRequestStatus.TENTATIVE, True, False),
        ],
    )
    def test_list_keeps_members_until_whatsapp_joined_after_grace(
        self, api_client, vettor_headers, sample_join_request, case
    ):
        status, joined_whatsapp, visible = case
        list_in_whatsapp(sample_join_request, _STATUS_TO_EVENT[status])
        api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": _STATUS_TO_EVENT[status]},
            content_type="application/json",
            **vettor_headers,
        )
        user = User.objects.get(phone_number=sample_join_request.phone_number)
        user.needs_onboarding = False
        user.onboarded_at = timezone.now() - timedelta(days=30)
        user.has_joined_whatsapp = joined_whatsapp
        user.save(update_fields=["needs_onboarding", "onboarded_at", "has_joined_whatsapp"])

        response = api_client.get("/api/community/join-requests/", **vettor_headers)
        ids = [r["id"] for r in response.json()]
        assert (str(sample_join_request.id) in ids) is visible

    def test_list_includes_whatsapp_joined_within_grace(
        self, api_client, vettor_headers, sample_join_request
    ):
        list_in_whatsapp(sample_join_request)
        api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        user = User.objects.get(phone_number=sample_join_request.phone_number)
        user.needs_onboarding = False
        user.onboarded_at = timezone.now() - timedelta(days=2)
        user.has_joined_whatsapp = True
        user.save(update_fields=["needs_onboarding", "onboarded_at", "has_joined_whatsapp"])

        response = api_client.get("/api/community/join-requests/", **vettor_headers)
        ids = [r["id"] for r in response.json()]
        assert str(sample_join_request.id) in ids

    def test_list_includes_approved_not_yet_onboarded(
        self, api_client, vettor_headers, sample_join_request
    ):
        list_in_whatsapp(sample_join_request)
        api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )
        response = api_client.get("/api/community/join-requests/", **vettor_headers)
        assert response.status_code == 200
        items = {r["id"]: r for r in response.json()}
        assert str(sample_join_request.id) in items
        assert items[str(sample_join_request.id)]["onboarded_at"] is None

    def test_list_keeps_pending_and_rejected_unaffected(self, api_client, vettor_headers, db):
        pending = JoinRequest.objects.create(
            first_name="Pending",
            last_name="Person",
            phone_number="+12025550101",
            status=JoinRequestStatus.PENDING,
        )
        rejected = JoinRequest.objects.create(
            first_name="Rejected",
            last_name="Person",
            phone_number="+12025550102",
            status=JoinRequestStatus.REJECTED,
        )
        approved = JoinRequest.objects.create(
            first_name="Onboarded",
            last_name="Person",
            phone_number="+12025550103",
            status=JoinRequestStatus.APPROVED,
        )
        User.objects.create_user(
            phone_number="+12025550103",
            first_name="Onboarded",
            last_name="Person",
            needs_onboarding=False,
            has_joined_whatsapp=True,
        )

        response = api_client.get("/api/community/join-requests/", **vettor_headers)
        assert response.status_code == 200
        ids = [r["id"] for r in response.json()]
        assert str(pending.id) in ids
        assert str(rejected.id) in ids
        assert str(approved.id) not in ids

    @pytest.mark.parametrize("status", [JoinRequestStatus.APPROVED, JoinRequestStatus.TENTATIVE])
    @pytest.mark.parametrize("stamp", ["attendance_paused_at", "restored_at"])
    def test_list_drops_paused_or_restored_members_rows(
        self, api_client, vettor_headers, sample_join_request, status, stamp
    ):
        list_in_whatsapp(sample_join_request, _STATUS_TO_EVENT[status])
        api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": _STATUS_TO_EVENT[status]},
            content_type="application/json",
            **vettor_headers,
        )
        user = User.objects.get(phone_number=sample_join_request.phone_number)
        user.has_joined_whatsapp = False
        setattr(user, stamp, timezone.now())
        user.save(update_fields=["has_joined_whatsapp", stamp])

        response = api_client.get("/api/community/join-requests/", **vettor_headers)
        ids = [r["id"] for r in response.json()]
        assert str(sample_join_request.id) not in ids

    def test_list_keeps_rows_decided_after_the_pause(self, api_client, vettor_headers, db):
        paused_at = timezone.now() - timedelta(days=3)
        User.objects.create_user(
            phone_number="+12025550104", first_name="Paused", attendance_paused_at=paused_at
        )
        old = JoinRequest.objects.create(
            first_name="Paused",
            phone_number="+12025550104",
            status=JoinRequestStatus.APPROVED,
            status_changed_at=paused_at - timedelta(days=30),
        )
        new = JoinRequest.objects.create(
            first_name="Paused",
            phone_number="+12025550104",
            status=JoinRequestStatus.TENTATIVE,
            status_changed_at=paused_at + timedelta(days=1),
        )

        ids = [
            r["id"]
            for r in api_client.get("/api/community/join-requests/", **vettor_headers).json()
        ]

        assert str(old.id) not in ids
        assert str(new.id) in ids


@pytest.mark.django_db
def test_list_drops_admitted_rows_of_archived_people_but_keeps_their_reapplication(
    api_client, vettor_headers, manage_users_headers, sample_join_request
):
    list_in_whatsapp(sample_join_request)
    api_client.patch(
        f"/api/community/join-requests/{sample_join_request.id}/",
        {"event": JoinRequestEvent.APPROVE},
        content_type="application/json",
        **vettor_headers,
    )
    user = User.objects.get(phone_number=sample_join_request.phone_number)
    assert (
        api_client.delete(f"/api/auth/users/{user.id}/", **manage_users_headers).status_code == 204
    )
    reapplication = JoinRequest.objects.create(
        first_name="Back",
        phone_number=sample_join_request.phone_number,
        status=JoinRequestStatus.PENDING,
    )

    ids = [
        r["id"] for r in api_client.get("/api/community/join-requests/", **vettor_headers).json()
    ]

    assert str(sample_join_request.id) not in ids
    assert str(reapplication.id) in ids
