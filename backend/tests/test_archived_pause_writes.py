from datetime import timedelta

import pytest
from community.models import Event, EventStatus, JoinRequestEvent
from community.validation import Code
from django.utils import timezone
from users.models import MembershipStatus, User

from tests._asserts import assert_error_code
from tests._users import make_user
from tests._whatsapp import list_in_whatsapp

pytestmark = pytest.mark.django_db


def _patch(api_client, headers, user, body):
    response = api_client.patch(
        f"/api/auth/users/{user.pk}/", body, content_type="application/json", **headers
    )
    assert response.status_code == 200
    user.refresh_from_db()
    return user


def _archive(api_client, headers, user):
    response = api_client.delete(f"/api/auth/users/{user.pk}/", **headers)
    assert response.status_code == 204
    user.refresh_from_db()
    return user


_PAUSE_WRITES = [
    (make_user, {"attendance_paused": True}, MembershipStatus.ATTENDANCE_PAUSED),
    (make_user, {"guidelines_paused": True}, MembershipStatus.GUIDELINES_PAUSED),
    (
        lambda **f: make_user(membership_status=MembershipStatus.GUIDELINES_PAUSED, **f),
        {"guidelines_paused": False},
        MembershipStatus.ATTENDANCE_PAUSED,
    ),
]
_PAUSE_WRITE_IDS = ["attendance-pause", "guidelines-pause", "guidelines-unpause"]
_LONG_AGO = timezone.now() - timedelta(days=30)


@pytest.mark.parametrize(("make", "body", "before"), _PAUSE_WRITES, ids=_PAUSE_WRITE_IDS)
def test_pause_writers_leave_an_archived_user_archived(
    api_client, manage_users_headers, make, body, before
):
    user = _archive(api_client, manage_users_headers, make(last_login=timezone.now()))
    archived_at = user.membership_status_changed_at
    user = _patch(api_client, manage_users_headers, user, body)
    assert user.membership_status == MembershipStatus.ARCHIVED
    assert user.status_before_archive == before
    assert user.is_guidelines_paused is (before == MembershipStatus.GUIDELINES_PAUSED)
    assert user.membership_status_changed_at == archived_at


@pytest.fixture
def patch_stamped_archived(api_client, manage_users_headers, django_capture_on_commit_callbacks):
    def patch(user, body):
        user = _archive(api_client, manage_users_headers, user)
        User.objects.filter(pk=user.pk).update(
            attendance_paused_at=_LONG_AGO, unpaused_at=_LONG_AGO, has_joined_whatsapp=True
        )
        with django_capture_on_commit_callbacks(execute=True):
            return _patch(api_client, manage_users_headers, user, body)

    return patch


@pytest.mark.parametrize(
    ("make", "body"), [case[:2] for case in _PAUSE_WRITES], ids=_PAUSE_WRITE_IDS
)
def test_pause_writers_only_record_the_pause_on_an_archived_user(
    patch_stamped_archived, fake_email_sender, make, body
):
    user = patch_stamped_archived(make(last_login=timezone.now()), body)
    assert (user.attendance_paused_at, user.unpaused_at) == (_LONG_AGO, _LONG_AGO)
    assert user.has_joined_whatsapp is True
    fake_email_sender.send.assert_not_called()


@pytest.mark.parametrize("body", [{"attendance_paused": True}, {"guidelines_paused": True}])
def test_pausing_an_archived_host_keeps_their_events(api_client, manage_users_headers, body):
    # Created after archiving, since archiving drafts a solo-hosted event itself.
    host = _archive(api_client, manage_users_headers, make_user(last_login=timezone.now()))
    event = Event.objects.create(
        title="potluck", start_datetime=timezone.now() + timedelta(days=3), created_by=host
    )
    event.co_hosts.add(host)
    _patch(api_client, manage_users_headers, host, body)
    event.refresh_from_db()
    assert event.status == EventStatus.ACTIVE


def test_approval_waits_for_a_pause_set_while_archived_to_be_lifted(
    api_client, manage_users_headers, vettor_headers, sample_join_request
):
    member = make_user(phone_number=sample_join_request.phone_number, last_login=timezone.now())
    member = _archive(api_client, manage_users_headers, member)
    _patch(api_client, manage_users_headers, member, {"guidelines_paused": True})
    list_in_whatsapp(sample_join_request)

    def approve():
        return api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": JoinRequestEvent.APPROVE},
            content_type="application/json",
            **vettor_headers,
        )

    assert_error_code(approve(), Code.JoinRequest.APPLICANT_GUIDELINES_PAUSED)
    member.refresh_from_db()
    assert member.archived_at is not None

    _patch(api_client, manage_users_headers, member, {"guidelines_paused": False})
    assert approve().status_code == 200
    member.refresh_from_db()
    assert member.membership_status == MembershipStatus.ATTENDANCE_PAUSED
    assert member.archived_at is None


@pytest.mark.parametrize(
    ("event", "status"),
    [
        (JoinRequestEvent.MARK_TENTATIVE, MembershipStatus.TENTATIVE),
        (JoinRequestEvent.APPROVE, MembershipStatus.ACTIVE_MEMBER),
    ],
)
def test_someone_archived_while_tentative_can_be_paused_until_an_admin_lifts_it(
    api_client, manage_users_headers, vettor_headers, sample_join_request, event, status
):
    person = make_user(
        phone_number=sample_join_request.phone_number,
        membership_status=MembershipStatus.TENTATIVE,
    )
    person = _archive(api_client, manage_users_headers, person)
    person = _patch(api_client, manage_users_headers, person, {"guidelines_paused": True})
    assert person.is_guidelines_paused
    if event == JoinRequestEvent.APPROVE:
        list_in_whatsapp(sample_join_request)

    def decide():
        return api_client.patch(
            f"/api/community/join-requests/{sample_join_request.id}/",
            {"event": event},
            content_type="application/json",
            **vettor_headers,
        )

    assert_error_code(decide(), Code.JoinRequest.APPLICANT_GUIDELINES_PAUSED)

    _patch(api_client, manage_users_headers, person, {"guidelines_paused": False})
    assert decide().status_code == 200
    person.refresh_from_db()
    assert person.membership_status == status
