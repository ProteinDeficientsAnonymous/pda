"""End-to-end tests for the event comments API."""

import json
from unittest.mock import patch

import pytest
from community.models import (
    Event,
    EventComment,
    EventRSVP,
    EventType,
    PageVisibility,
    RSVPStatus,
)
from django.utils import timezone
from users.models import MembershipStatus, User
from users.roles import Role

from tests._auth import auth_headers_for
from tests._time import future_iso
from tests._users import make_attendance_paused, make_user


@pytest.fixture
def event(db, test_user):
    return Event.objects.create(
        title="Test Event",
        start_datetime=future_iso(days=30),
        created_by=test_user,
    )


@pytest.mark.django_db
class TestGetComments:
    def test_get_empty_unauthed(self, api_client, event):
        response = api_client.get(f"/api/community/events/{event.id}/comments/")
        assert response.status_code == 200, response.content
        body = response.json()
        assert body["items"] == []
        assert body["can_post"] is False
        assert body["cannot_post_reason"] == "login_required"

    def test_unauthed_on_public_rsvp_event_is_prompted_to_rsvp_not_login(
        self, api_client, db, test_user
    ):
        event = Event.objects.create(
            title="Public Event",
            start_datetime=future_iso(days=30),
            created_by=test_user,
            event_type=EventType.OFFICIAL,
            visibility=PageVisibility.PUBLIC,
            rsvp_enabled=True,
        )
        response = api_client.get(f"/api/community/events/{event.id}/comments/")
        assert response.status_code == 200, response.content
        body = response.json()
        assert body["items"] == []
        assert body["can_post"] is False
        assert body["cannot_post_reason"] == "rsvp_required"

    def test_bystander_without_rsvp_cannot_see_comment_content(self, api_client, event, test_user):
        EventComment.objects.create(event=event, author=test_user, body="host comment")
        bystander = User.objects.create_user(
            phone_number="+12025550910",
            password="bystanderpass",
            first_name="Bystander",
        )
        headers = auth_headers_for(bystander)
        response = api_client.get(f"/api/community/events/{event.id}/comments/", **headers)
        assert response.status_code == 200, response.content
        body = response.json()
        assert body["items"] == []
        assert body["can_post"] is False
        assert body["cannot_post_reason"] == "rsvp_required"

    def test_rsvpd_member_can_see_comment_content(self, api_client, event, test_user):
        EventComment.objects.create(event=event, author=test_user, body="host comment")
        member = User.objects.create_user(
            phone_number="+12025550911",
            password="memberpass",
            first_name="Member",
        )
        EventRSVP.objects.create(event=event, user=member, status=RSVPStatus.ATTENDING)
        headers = auth_headers_for(member)
        response = api_client.get(f"/api/community/events/{event.id}/comments/", **headers)
        assert response.status_code == 200, response.content
        body = response.json()
        assert len(body["items"]) == 1
        assert body["items"][0]["body"] == "host comment"
        assert body["can_post"] is True
        assert body["cannot_post_reason"] is None

    def test_cohost_can_see_comment_content_without_rsvp(self, api_client, event, test_user):
        EventComment.objects.create(event=event, author=test_user, body="host comment")
        cohost = User.objects.create_user(
            phone_number="+12025550912",
            password="cohostpass",
            first_name="Cohost",
        )
        event.co_hosts.add(cohost)
        headers = auth_headers_for(cohost)
        response = api_client.get(f"/api/community/events/{event.id}/comments/", **headers)
        assert response.status_code == 200, response.content
        body = response.json()
        assert len(body["items"]) == 1
        assert body["can_post"] is True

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
        self, api_client, auth_headers, event, fields, has_profile
    ):
        author = make_user(**fields)
        comment = EventComment.objects.create(event=event, author=author, body="hi")
        EventComment.objects.create(event=event, author=author, body="reply", parent=comment)

        profile = api_client.get(f"/api/auth/users/{author.pk}/profile/", **auth_headers)
        assert (profile.status_code == 200) is has_profile

        response = api_client.get(f"/api/community/events/{event.id}/comments/", **auth_headers)
        item = response.json()["items"][0]
        assert item["author_has_profile"] is has_profile
        assert item["replies"][0]["author_has_profile"] is has_profile


@pytest.fixture
def rsvp_user(db):
    return User.objects.create_user(
        phone_number="+12025550303",
        password="rsvppass123",
        first_name="RSVP",
        last_name="Member",
    )


@pytest.fixture
def rsvp_headers(rsvp_user):
    return auth_headers_for(rsvp_user)


@pytest.fixture
def event_with_rsvp(db, event, rsvp_user):
    EventRSVP.objects.create(event=event, user=rsvp_user, status=RSVPStatus.ATTENDING)
    return event


@pytest.mark.django_db
class TestPostComment:
    def test_post_requires_auth(self, api_client, event):
        response = api_client.post(
            f"/api/community/events/{event.id}/comments/",
            data=json.dumps({"body": "hi"}),
            content_type="application/json",
        )
        assert response.status_code == 403
        assert response.json()["detail"][0]["code"] == "comment.rsvp_required"

    def test_post_requires_rsvp(self, api_client, event):
        # A logged-in user who is NOT the creator, not a co-host, not an admin,
        # and has no RSVP. Hosts/admins bypass the RSVP gate; bystanders don't.
        bystander = User.objects.create_user(
            phone_number="+12025550909",
            password="bystanderpass",
            first_name="Bystander",
        )
        headers = auth_headers_for(bystander)
        response = api_client.post(
            f"/api/community/events/{event.id}/comments/",
            data=json.dumps({"body": "hi"}),
            content_type="application/json",
            **headers,
        )
        assert response.status_code == 403
        assert response.json()["detail"][0]["code"] == "comment.rsvp_required"

    def test_event_creator_can_post_without_rsvp(self, api_client, auth_headers, event):
        # test_user is event.created_by; no EventRSVP exists for them.
        response = api_client.post(
            f"/api/community/events/{event.id}/comments/",
            data=json.dumps({"body": "host comment"}),
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 201, response.content
        assert response.json()["body"] == "host comment"

    def test_post_creates_comment(self, api_client, rsvp_headers, event_with_rsvp):
        response = api_client.post(
            f"/api/community/events/{event_with_rsvp.id}/comments/",
            data=json.dumps({"body": "first comment"}),
            content_type="application/json",
            **rsvp_headers,
        )
        assert response.status_code == 201, response.content
        body = response.json()
        assert body["body"] == "first comment"
        assert body["is_deleted"] is False
        assert body["replies"] == []
        assert body["reactions"] == []
        assert body["can_delete"] is True  # author can delete

    def test_post_rejects_empty_body(self, api_client, rsvp_headers, event_with_rsvp):
        response = api_client.post(
            f"/api/community/events/{event_with_rsvp.id}/comments/",
            data=json.dumps({"body": ""}),
            content_type="application/json",
            **rsvp_headers,
        )
        assert response.status_code == 422

    def test_post_rejects_oversize_body(self, api_client, rsvp_headers, event_with_rsvp):
        response = api_client.post(
            f"/api/community/events/{event_with_rsvp.id}/comments/",
            data=json.dumps({"body": "x" * 501}),
            content_type="application/json",
            **rsvp_headers,
        )
        assert response.status_code == 422

    def test_post_broadcasts_event_update(self, api_client, rsvp_headers, event_with_rsvp):
        with patch("community.events.comments.broadcast_event_comment_update") as mock_broadcast:
            response = api_client.post(
                f"/api/community/events/{event_with_rsvp.id}/comments/",
                data=json.dumps({"body": "first comment"}),
                content_type="application/json",
                **rsvp_headers,
            )
        assert response.status_code == 201, response.content
        mock_broadcast.assert_called_once()
        assert mock_broadcast.call_args.args[0].id == event_with_rsvp.id


@pytest.mark.django_db
class TestPostReply:
    def test_reply_to_top_level_comment(self, api_client, rsvp_headers, event_with_rsvp, rsvp_user):
        parent = EventComment.objects.create(event=event_with_rsvp, author=rsvp_user, body="parent")
        response = api_client.post(
            f"/api/community/events/{event_with_rsvp.id}/comments/{parent.id}/replies/",
            data=json.dumps({"body": "reply"}),
            content_type="application/json",
            **rsvp_headers,
        )
        assert response.status_code == 201, response.content
        # The reply itself is returned (shape: EventCommentReplyOut)
        body = response.json()
        assert body["body"] == "reply"
        assert body["is_deleted"] is False

    def test_reply_to_reply_fails_422(self, api_client, rsvp_headers, event_with_rsvp, rsvp_user):
        parent = EventComment.objects.create(event=event_with_rsvp, author=rsvp_user, body="parent")
        reply = EventComment.objects.create(
            event=event_with_rsvp, author=rsvp_user, body="reply", parent=parent
        )
        response = api_client.post(
            f"/api/community/events/{event_with_rsvp.id}/comments/{reply.id}/replies/",
            data=json.dumps({"body": "nested"}),
            content_type="application/json",
            **rsvp_headers,
        )
        assert response.status_code == 422
        assert response.json()["detail"][0]["code"] == "comment.reply_depth_exceeded"

    def test_reply_broadcasts_event_update(
        self, api_client, rsvp_headers, event_with_rsvp, rsvp_user
    ):
        parent = EventComment.objects.create(event=event_with_rsvp, author=rsvp_user, body="parent")
        with patch("community.events.comments.broadcast_event_comment_update") as mock_broadcast:
            response = api_client.post(
                f"/api/community/events/{event_with_rsvp.id}/comments/{parent.id}/replies/",
                data=json.dumps({"body": "reply"}),
                content_type="application/json",
                **rsvp_headers,
            )
        assert response.status_code == 201, response.content
        mock_broadcast.assert_called_once()
        assert mock_broadcast.call_args.args[0].id == event_with_rsvp.id

    def test_reply_to_deleted_parent_404(
        self, api_client, rsvp_headers, event_with_rsvp, rsvp_user
    ):
        parent = EventComment.objects.create(event=event_with_rsvp, author=rsvp_user, body="parent")
        parent.deleted_at = timezone.now()
        parent.save(update_fields=["deleted_at"])
        response = api_client.post(
            f"/api/community/events/{event_with_rsvp.id}/comments/{parent.id}/replies/",
            data=json.dumps({"body": "reply"}),
            content_type="application/json",
            **rsvp_headers,
        )
        assert response.status_code == 404


@pytest.fixture
def admin_user(db):
    user = User.objects.create_user(
        phone_number="+12025550404",
        password="adminpass123",
        first_name="Admin",
    )
    admin_role, _ = Role.objects.get_or_create(name="admin", defaults={"is_default": True})
    if not admin_role.is_default:
        admin_role.is_default = True
        admin_role.save(update_fields=["is_default"])
    user.roles.add(admin_role)
    return user


@pytest.fixture
def admin_headers(admin_user):
    return auth_headers_for(admin_user)


@pytest.mark.django_db
class TestDeleteComment:
    def test_author_can_delete_own(self, api_client, rsvp_headers, event_with_rsvp, rsvp_user):
        comment = EventComment.objects.create(event=event_with_rsvp, author=rsvp_user, body="mine")
        response = api_client.delete(
            f"/api/community/events/{event_with_rsvp.id}/comments/{comment.id}/",
            **rsvp_headers,
        )
        assert response.status_code == 204
        comment.refresh_from_db()
        assert comment.deleted_at is not None

    def test_other_rsvper_cannot_delete(self, api_client, event_with_rsvp):
        # A plain RSVP'd member who is not the event creator or admin
        bystander = User.objects.create_user(
            phone_number="+12025550606",
            password="bystanderpass",
            first_name="Bystander",
        )
        EventRSVP.objects.create(event=event_with_rsvp, user=bystander, status=RSVPStatus.ATTENDING)
        bystander_headers = auth_headers_for(bystander)

        author = User.objects.create_user(
            phone_number="+12025550505",
            password="authorpass",
            first_name="Author",
        )
        EventRSVP.objects.create(event=event_with_rsvp, user=author, status=RSVPStatus.ATTENDING)
        comment = EventComment.objects.create(event=event_with_rsvp, author=author, body="theirs")
        response = api_client.delete(
            f"/api/community/events/{event_with_rsvp.id}/comments/{comment.id}/",
            **bystander_headers,
        )
        assert response.status_code == 403

    def test_event_creator_can_delete_others(self, api_client, auth_headers, event, rsvp_user):
        # event.created_by is test_user (auth_headers); comment is by rsvp_user
        comment = EventComment.objects.create(event=event, author=rsvp_user, body="theirs")
        response = api_client.delete(
            f"/api/community/events/{event.id}/comments/{comment.id}/",
            **auth_headers,
        )
        assert response.status_code == 204
        comment.refresh_from_db()
        assert comment.deleted_at is not None

    def test_admin_can_delete_others(self, api_client, admin_headers, event, rsvp_user):
        comment = EventComment.objects.create(event=event, author=rsvp_user, body="theirs")
        response = api_client.delete(
            f"/api/community/events/{event.id}/comments/{comment.id}/",
            **admin_headers,
        )
        assert response.status_code == 204

    def test_delete_requires_auth(self, api_client, event_with_rsvp, rsvp_user):
        comment = EventComment.objects.create(event=event_with_rsvp, author=rsvp_user, body="mine")
        response = api_client.delete(
            f"/api/community/events/{event_with_rsvp.id}/comments/{comment.id}/"
        )
        assert response.status_code == 403

    def test_double_delete_is_idempotent(
        self, api_client, rsvp_headers, event_with_rsvp, rsvp_user
    ):
        comment = EventComment.objects.create(event=event_with_rsvp, author=rsvp_user, body="mine")
        first = api_client.delete(
            f"/api/community/events/{event_with_rsvp.id}/comments/{comment.id}/",
            **rsvp_headers,
        )
        second = api_client.delete(
            f"/api/community/events/{event_with_rsvp.id}/comments/{comment.id}/",
            **rsvp_headers,
        )
        assert first.status_code == 204
        assert second.status_code == 204

    def test_delete_broadcasts_event_update(
        self, api_client, rsvp_headers, event_with_rsvp, rsvp_user
    ):
        comment = EventComment.objects.create(event=event_with_rsvp, author=rsvp_user, body="mine")
        with patch("community.events.comments.broadcast_event_comment_update") as mock_broadcast:
            response = api_client.delete(
                f"/api/community/events/{event_with_rsvp.id}/comments/{comment.id}/",
                **rsvp_headers,
            )
        assert response.status_code == 204
        mock_broadcast.assert_called_once()
        assert mock_broadcast.call_args.args[0].id == event_with_rsvp.id


@pytest.mark.django_db
class TestCommentVisibility:
    def test_invite_only_non_invitee_cannot_list(self, api_client, db, rsvp_user, rsvp_headers):
        creator = rsvp_user  # using rsvp_user as the event creator
        stranger = User.objects.create_user(
            phone_number="+12025550606",
            password="strangerpass",
            first_name="Stranger",
        )
        stranger_headers = auth_headers_for(stranger)
        event = Event.objects.create(
            title="Invite-only",
            start_datetime=future_iso(days=30),
            created_by=creator,
            visibility=PageVisibility.INVITE_ONLY,
        )
        response = api_client.get(
            f"/api/community/events/{event.id}/comments/",
            **stranger_headers,
        )
        # can_see_invite_only returns False → enforce_event_read_visibility
        # raises Code.Event.PERM_DENIED with status 403.
        assert response.status_code == 403

    def test_invite_only_invitee_can_list(self, api_client, db, rsvp_user, rsvp_headers):
        creator = rsvp_user
        event = Event.objects.create(
            title="Invite-only",
            start_datetime=future_iso(days=30),
            created_by=creator,
            visibility=PageVisibility.INVITE_ONLY,
        )
        # rsvp_user is the creator, so they can always see
        response = api_client.get(
            f"/api/community/events/{event.id}/comments/",
            **rsvp_headers,
        )
        assert response.status_code == 200


@pytest.mark.django_db
class TestLimitedViewerComments:
    @pytest.fixture
    def community_event(self, test_user):
        return Event.objects.create(
            title="Community Potluck",
            start_datetime=future_iso(days=30),
            created_by=test_user,
            event_type=EventType.COMMUNITY,
            visibility=PageVisibility.PUBLIC,
            rsvp_enabled=True,
        )

    @pytest.mark.parametrize(
        "make_limited",
        [
            lambda: make_user(membership_status=MembershipStatus.TENTATIVE),
            make_attendance_paused,
        ],
        ids=["tentative", "attendance_paused"],
    )
    def test_limited_user_is_told_members_only_not_login(
        self, api_client, community_event, make_limited
    ):
        EventComment.objects.create(
            event=community_event, author=community_event.created_by, body="hi"
        )
        response = api_client.get(
            f"/api/community/events/{community_event.id}/comments/",
            **auth_headers_for(make_limited()),
        )
        assert response.status_code == 200, response.content
        body = response.json()
        assert body["items"] == []
        assert body["can_post"] is False
        assert body["cannot_post_reason"] == "members_only"

    def test_limited_user_still_cannot_post(self, api_client, community_event):
        tentative = make_user(membership_status=MembershipStatus.TENTATIVE)
        response = api_client.post(
            f"/api/community/events/{community_event.id}/comments/",
            data=json.dumps({"body": "hi"}),
            content_type="application/json",
            **auth_headers_for(tentative),
        )
        assert response.status_code == 403, response.content
        assert not EventComment.objects.filter(event=community_event).exists()
