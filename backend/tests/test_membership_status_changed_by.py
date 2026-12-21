import pytest
from community.models import JoinRequestEvent
from community.validation import InvalidStateTransition
from django.utils import timezone
from users.models import MembershipStatus, User

from tests._auth import auth_headers_for
from tests._public_rsvp_helpers import make_official_event, post
from tests._users import make_user
from tests._whatsapp import list_in_whatsapp

pytestmark = pytest.mark.django_db

_DECISION_EVENTS = (JoinRequestEvent.MARK_TENTATIVE, JoinRequestEvent.APPROVE)


@pytest.mark.parametrize("event", _DECISION_EVENTS)
def test_vetting_a_new_applicant_records_the_vetter(
    api_client, vettor_user, vettor_headers, sample_join_request, event
):
    list_in_whatsapp(sample_join_request, event)
    response = api_client.patch(
        f"/api/community/join-requests/{sample_join_request.id}/",
        {"event": event},
        content_type="application/json",
        **vettor_headers,
    )
    assert response.status_code == 200
    user = User.objects.get(phone_number=sample_join_request.phone_number)
    assert user.membership_status_changed_by == vettor_user


@pytest.mark.parametrize("event", _DECISION_EVENTS)
@pytest.mark.parametrize("status", [MembershipStatus.NONE, MembershipStatus.ARCHIVED])
def test_vetting_an_existing_account_records_the_vetter(
    api_client, vettor_user, sample_join_request, event, status
):
    archived_at = timezone.now() if status == MembershipStatus.ARCHIVED else None
    existing = make_user(
        phone_number=sample_join_request.phone_number,
        membership_status=status,
        archived_at=archived_at,
    )
    sample_join_request.user = existing
    sample_join_request.save(update_fields=["user"])
    list_in_whatsapp(sample_join_request, event)
    response = api_client.patch(
        f"/api/community/join-requests/{sample_join_request.id}/",
        {"event": event},
        content_type="application/json",
        **auth_headers_for(vettor_user),
    )
    assert response.status_code == 200
    existing.refresh_from_db()
    assert existing.membership_status != status
    assert existing.membership_status_changed_by == vettor_user


def test_public_rsvp_stamps_no_actor(api_client):
    assert post(api_client, make_official_event()).status_code in (200, 201)
    rsvper = User.objects.get(membership_status=MembershipStatus.NONE)
    assert rsvper.membership_status_changed_at is not None
    assert rsvper.membership_status_changed_by is None


def test_rejected_same_status_transition_keeps_the_stamp():
    member = make_user()
    with pytest.raises(InvalidStateTransition):
        member.approve_membership(by=member)
    assert member.membership_status_changed_at is None


@pytest.mark.parametrize(
    ("make", "body"),
    [
        (make_user, {"attendance_paused": True}),
        (make_user, {"guidelines_paused": True}),
        (
            lambda: make_user(membership_status=MembershipStatus.GUIDELINES_PAUSED),
            {"guidelines_paused": False},
        ),
    ],
    ids=["attendance-pause", "guidelines-pause", "guidelines-unpause"],
)
def test_pause_changes_record_the_admin(
    api_client, manage_users_user, manage_users_headers, make, body
):
    member = make()
    response = api_client.patch(
        f"/api/auth/users/{member.pk}/",
        body,
        content_type="application/json",
        **manage_users_headers,
    )
    assert response.status_code == 200
    member.refresh_from_db()
    assert member.membership_status_changed_by == manage_users_user


def test_archive_records_the_admin(api_client, manage_users_user, manage_users_headers):
    member = make_user(last_login=timezone.now())
    response = api_client.delete(f"/api/auth/users/{member.pk}/", **manage_users_headers)
    assert response.status_code == 204
    member.refresh_from_db()
    assert member.membership_status_changed_by == manage_users_user


def test_self_delete_records_the_user(api_client):
    member = make_user(password="testpass123")
    response = api_client.post(
        "/api/auth/me/delete/",
        {"password": "testpass123"},
        content_type="application/json",
        **auth_headers_for(member),
    )
    assert response.status_code == 204
    member.refresh_from_db()
    assert member.membership_status_changed_by == member
