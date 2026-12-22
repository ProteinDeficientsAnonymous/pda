import pytest
from community.models import Event, EventComment
from django.utils import timezone
from users.models import MembershipStatus

from tests._time import future_iso
from tests._users import make_user


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("fields", "has_profile"),
    [
        ({}, True),
        ({"needs_onboarding": True}, False),
        ({"is_active": False}, False),
        ({"membership_status": MembershipStatus.NONE}, False),
        ({"membership_status": MembershipStatus.TENTATIVE}, False),
        ({"membership_status": MembershipStatus.GUIDELINES_PAUSED}, False),
        (
            {
                "membership_status": MembershipStatus.ARCHIVED,
                "archived_at": timezone.now(),
            },
            False,
        ),
    ],
)
def test_author_has_profile_matches_profile_endpoint(
    api_client, auth_headers, test_user, fields, has_profile
):
    event = Event.objects.create(
        title="Test Event", start_datetime=future_iso(days=30), created_by=test_user
    )
    author = make_user(**fields)
    comment = EventComment.objects.create(event=event, author=author, body="hi")
    EventComment.objects.create(event=event, author=author, body="reply", parent=comment)

    profile = api_client.get(f"/api/auth/users/{author.pk}/profile/", **auth_headers)
    assert (profile.status_code == 200) is has_profile

    response = api_client.get(f"/api/community/events/{event.id}/comments/", **auth_headers)
    item = response.json()["items"][0]
    assert item["author_has_profile"] is has_profile
    assert item["replies"][0]["author_has_profile"] is has_profile
