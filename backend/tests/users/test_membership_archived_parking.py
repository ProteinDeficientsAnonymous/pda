import uuid

import pytest
from community.validation import Code, InvalidStateTransition
from django.utils import timezone
from users.models import MembershipEvent, MembershipStatus, User


def _archived(before_archive: MembershipStatus) -> User:
    return User(
        id=uuid.uuid4(),
        phone_number="+13125559998",
        membership_status=MembershipStatus.ARCHIVED,
        archived_at=timezone.now(),
        status_before_archive=before_archive,
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    ("before_archive", "event"),
    [
        (MembershipStatus.NONE, MembershipEvent.PAUSE_FOR_GUIDELINES),
        (MembershipStatus.NONE, MembershipEvent.PAUSE_FOR_ATTENDANCE),
        (MembershipStatus.TENTATIVE, MembershipEvent.PAUSE_FOR_ATTENDANCE),
    ],
)
def test_archived_non_member_cannot_be_parked_into_a_pause(before_archive, event):
    user = _archived(before_archive)
    pause = (
        user.apply_guidelines_pause
        if event == MembershipEvent.PAUSE_FOR_GUIDELINES
        else user.apply_attendance_pause
    )

    with pytest.raises(InvalidStateTransition) as exc_info:
        pause(by=None)

    assert exc_info.value.code == Code.User.INVALID_STATUS_TRANSITION
    assert user.status_before_archive == before_archive


@pytest.mark.unit
def test_lifting_an_archived_tentative_persons_pause_returns_them_to_tentative():
    user = _archived(MembershipStatus.TENTATIVE)

    user.apply_guidelines_pause(by=None)
    user.apply_guidelines_pause(by=None)
    assert user.is_guidelines_paused

    fields = user.lift_guidelines_pause(by=None)

    assert set(fields) == {"status_before_archive", "tentative_before_pause"}
    assert user.status_before_archive == MembershipStatus.TENTATIVE
    assert user.tentative_before_pause is False
    assert user.is_archived


@pytest.mark.unit
@pytest.mark.parametrize("event", ["mark_tentative", "approve_membership"])
def test_someone_paused_from_tentative_stays_archived_until_the_pause_is_lifted(event):
    user = _archived(MembershipStatus.TENTATIVE)
    user.apply_guidelines_pause(by=None)

    with pytest.raises(InvalidStateTransition) as exc_info:
        getattr(user, event)(by=None)

    assert exc_info.value.code == Code.User.INVALID_STATUS_TRANSITION
    assert user.is_archived
    assert user.is_guidelines_paused


@pytest.mark.unit
def test_lifting_an_archived_members_pause_leaves_an_attendance_pause():
    user = _archived(MembershipStatus.ACTIVE_MEMBER)

    user.apply_guidelines_pause(by=None)
    user.lift_guidelines_pause(by=None)

    assert user.status_before_archive == MembershipStatus.ATTENDANCE_PAUSED


@pytest.mark.unit
def test_archived_tentative_unarchives_back_to_tentative():
    user = _archived(MembershipStatus.TENTATIVE)

    user.mark_tentative(by=None)

    assert user.membership_status == MembershipStatus.TENTATIVE
    assert user.archived_at is None
