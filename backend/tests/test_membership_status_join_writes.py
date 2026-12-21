import pytest
from community.join_requests.approval import maybe_promote_tentative
from community.models import JoinRequestEvent, JoinRequestStatus
from django.utils import timezone
from users._archive_user import archive_user
from users.models import MEMBER_STATUSES, MembershipStatus, User

from tests._public_rsvp_helpers import make_public_rsvper
from tests._tentative_helpers import open_official_event, tentative_user_with_rsvp
from tests._users import make_user
from tests._whatsapp import list_in_whatsapp

__all__ = ["open_official_event"]

pytestmark = pytest.mark.django_db

_STATUS_TO_EVENT = {
    JoinRequestStatus.TENTATIVE: JoinRequestEvent.MARK_TENTATIVE,
    JoinRequestStatus.APPROVED: JoinRequestEvent.APPROVE,
    JoinRequestStatus.REJECTED: JoinRequestEvent.REJECT,
}


def _decide(api_client, headers, join_request, status):
    list_in_whatsapp(join_request, _STATUS_TO_EVENT[status])
    response = api_client.patch(
        f"/api/community/join-requests/{join_request.id}/",
        {"event": _STATUS_TO_EVENT[status]},
        content_type="application/json",
        **headers,
    )
    assert response.status_code == 200
    join_request.refresh_from_db()
    return join_request.user


def _assert_in_sync(user):
    user.refresh_from_db()
    assert user.is_member == (user.membership_status in MEMBER_STATUSES)
    return user.membership_status


def test_tentative_creates_tentative_user(api_client, vettor_headers, sample_join_request):
    user = _decide(api_client, vettor_headers, sample_join_request, JoinRequestStatus.TENTATIVE)
    assert _assert_in_sync(user) == MembershipStatus.TENTATIVE


def test_tentative_moves_linked_public_rsvper(api_client, vettor_headers, sample_join_request):
    rsvper = make_public_rsvper(sample_join_request.phone_number, "sprout@example.test")
    sample_join_request.user = rsvper
    sample_join_request.save(update_fields=["user"])
    _decide(api_client, vettor_headers, sample_join_request, JoinRequestStatus.TENTATIVE)
    assert _assert_in_sync(rsvper) == MembershipStatus.TENTATIVE


def test_rejecting_public_rsvper_leaves_status(api_client, vettor_headers, sample_join_request):
    rsvper = make_public_rsvper(sample_join_request.phone_number, "sprout@example.test")
    sample_join_request.user = rsvper
    sample_join_request.save(update_fields=["user"])
    _decide(api_client, vettor_headers, sample_join_request, JoinRequestStatus.REJECTED)
    assert _assert_in_sync(rsvper) == MembershipStatus.NONE


def test_approving_tentative_user_makes_member(api_client, vettor_headers, sample_join_request):
    user = _decide(api_client, vettor_headers, sample_join_request, JoinRequestStatus.TENTATIVE)
    _decide(api_client, vettor_headers, sample_join_request, JoinRequestStatus.APPROVED)
    assert _assert_in_sync(user) == MembershipStatus.ACTIVE_MEMBER


def test_approving_public_rsvper_makes_member(api_client, vettor_headers, sample_join_request):
    rsvper = make_public_rsvper(sample_join_request.phone_number, "sprout@example.test")
    sample_join_request.user = rsvper
    sample_join_request.save(update_fields=["user"])
    _decide(api_client, vettor_headers, sample_join_request, JoinRequestStatus.APPROVED)
    assert _assert_in_sync(rsvper) == MembershipStatus.ACTIVE_MEMBER


def test_reapproving_archived_member_makes_member(api_client, vettor_headers, sample_join_request):
    member = make_user(
        phone_number=sample_join_request.phone_number,
        membership_status=MembershipStatus.ARCHIVED,
        archived_at=timezone.now(),
    )
    _decide(api_client, vettor_headers, sample_join_request, JoinRequestStatus.APPROVED)
    assert _assert_in_sync(member) == MembershipStatus.ACTIVE_MEMBER


def test_approving_linked_archived_applicant_reactivates(
    api_client, vettor_headers, sample_join_request
):
    applicant = make_user(
        phone_number=sample_join_request.phone_number,
        membership_status=MembershipStatus.ARCHIVED,
        archived_at=timezone.now(),
    )
    sample_join_request.user = applicant
    sample_join_request.save(update_fields=["user"])
    _decide(api_client, vettor_headers, sample_join_request, JoinRequestStatus.APPROVED)
    applicant.refresh_from_db()
    assert applicant.archived_at is None
    assert applicant.is_member is True


def test_check_in_promotes_tentative_to_member(
    sample_join_request, vettor_user, open_official_event
):
    user = tentative_user_with_rsvp(sample_join_request, open_official_event, vettor_user)
    assert maybe_promote_tentative(user, open_official_event, vettor_user)
    assert _assert_in_sync(user) == MembershipStatus.ACTIVE_MEMBER
    assert user.membership_status_changed_by == vettor_user


def test_check_in_promote_locks_row_for_update(
    sample_join_request, vettor_user, open_official_event, monkeypatch
):
    from django.db import transaction
    from users.models import User

    user = tentative_user_with_rsvp(sample_join_request, open_official_event, vettor_user)
    original = User.objects.select_for_update
    called = False

    def spy(*args, **kwargs):
        nonlocal called
        called = True
        return original(*args, **kwargs)

    monkeypatch.setattr(User.objects, "select_for_update", spy)
    with transaction.atomic():
        assert maybe_promote_tentative(user, open_official_event, vettor_user)
    assert called


def test_check_in_promote_returns_none_when_concurrent_check_in_won(
    sample_join_request, vettor_user, open_official_event
):
    from django.db import transaction

    stale = tentative_user_with_rsvp(sample_join_request, open_official_event, vettor_user)
    User.objects.filter(pk=stale.pk).update(membership_status=MembershipStatus.ACTIVE_MEMBER)

    with transaction.atomic():
        assert maybe_promote_tentative(stale, open_official_event, vettor_user) is None
    sample_join_request.refresh_from_db()
    assert sample_join_request.status == JoinRequestStatus.TENTATIVE


def test_reapproving_archived_applicant_makes_member(
    api_client, vettor_headers, sample_join_request
):
    applicant = make_user(
        phone_number=sample_join_request.phone_number,
        membership_status=MembershipStatus.ARCHIVED,
        archived_at=timezone.now(),
    )
    _decide(api_client, vettor_headers, sample_join_request, JoinRequestStatus.APPROVED)
    assert _assert_in_sync(applicant) == MembershipStatus.ACTIVE_MEMBER
    assert applicant.roles.filter(name="member").exists()


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (MembershipStatus.GUIDELINES_PAUSED, MembershipStatus.GUIDELINES_PAUSED),
        (MembershipStatus.ATTENDANCE_PAUSED, MembershipStatus.ATTENDANCE_PAUSED),
        (MembershipStatus.ACTIVE_MEMBER, MembershipStatus.ACTIVE_MEMBER),
        (None, MembershipStatus.ACTIVE_MEMBER),
    ],
)
def test_reapproving_archived_member_restores_their_pause(
    api_client, vettor_headers, sample_join_request, before, after
):
    paused = make_user(
        phone_number=sample_join_request.phone_number,
        membership_status=MembershipStatus.ARCHIVED,
        status_before_archive=before,
        attendance_paused_at=timezone.now(),
        archived_at=timezone.now(),
    )
    _decide(api_client, vettor_headers, sample_join_request, JoinRequestStatus.APPROVED)
    paused.refresh_from_db()
    assert paused.membership_status == after
    assert paused.status_before_archive is None
    is_attendance_paused = after == MembershipStatus.ATTENDANCE_PAUSED
    assert (paused.attendance_paused_at is not None) == is_attendance_paused


@pytest.mark.parametrize(
    "status", [MembershipStatus.GUIDELINES_PAUSED, MembershipStatus.ATTENDANCE_PAUSED]
)
def test_archiving_remembers_the_pause(rf, status):
    paused = make_user(membership_status=status)
    archive_user(rf.get("/"), paused)
    paused.refresh_from_db()
    assert paused.status_before_archive == status


@pytest.mark.parametrize(
    ("restored", "change", "after"),
    [
        (None, User.apply_guidelines_pause, MembershipStatus.GUIDELINES_PAUSED),
        (
            MembershipStatus.GUIDELINES_PAUSED,
            User.lift_guidelines_pause,
            MembershipStatus.ATTENDANCE_PAUSED,
        ),
    ],
    ids=["apply", "lift"],
)
def test_guidelines_pause_on_an_archived_user_sets_the_restored_pause(restored, change, after):
    archived = make_user(archived_at=timezone.now(), status_before_archive=restored)
    change(archived, by=None)
    assert archived.membership_status == MembershipStatus.ARCHIVED
    assert archived.status_before_archive == after
