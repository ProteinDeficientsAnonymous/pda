import json
import uuid
from datetime import timedelta

import pytest
from audit.models import AuditLogEntry
from community.models import IdeaWall, WallNote
from community.validation import Code
from django.utils import timezone
from notifications.models import Notification
from users.models import MembershipStatus
from users.permissions import PermissionKey
from users.roles import Role

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for
from tests._query_counts import assert_constant_queries
from tests._users import make_user

URL = "/api/community/suggestions/admin/walls/"


@pytest.fixture
def admin():
    return make_user(PermissionKey.MANAGE_SUGGESTIONS)


@pytest.fixture
def headers(admin):
    return auth_headers_for(admin)


def send(client, method, url, headers, payload=None):
    body = {} if payload is None else {"data": json.dumps(payload)}
    return getattr(client, method)(url, content_type="application/json", **body, **headers)


@pytest.mark.django_db
class TestGate:
    def test_member_403_without_lookup(self, api_client):
        wall = IdeaWall.objects.create(prompt="secret plans")
        member = auth_headers_for(make_user())
        for wall_id in (wall.id, uuid.uuid4()):
            resp = send(api_client, "post", f"{URL}{wall_id}/close/", member)
            assert resp.status_code == 403
            assert b"secret plans" not in resp.content
        assert send(api_client, "get", URL, member).status_code == 403


@pytest.mark.django_db
class TestCrud:
    def test_create(self, api_client, admin, headers, django_capture_on_commit_callbacks):
        with django_capture_on_commit_callbacks(execute=True):
            resp = send(api_client, "post", URL, headers, {"prompt": " potluck ideas? "})
        assert resp.status_code == 201
        body = resp.json()
        assert (body["prompt"], body["is_open"], body["invited_users"]) == (
            "potluck ideas?",
            True,
            [],
        )
        assert IdeaWall.objects.get().created_by_id == admin.id
        entry = AuditLogEntry.objects.get(action="idea_wall_created")
        assert (entry.target_type, entry.target_id) == ("idea_wall", body["id"])

    def test_create_past_close_400(self, api_client, headers):
        past = (timezone.now() - timedelta(hours=1)).isoformat()
        resp = send(api_client, "post", URL, headers, {"prompt": "p", "closes_at": past})
        assert_error_code(resp, Code.Suggestion.CLOSES_AT_PAST)

    def test_patch_prompt_only(self, api_client, headers):
        closes = timezone.now() + timedelta(days=3)
        wall = IdeaWall.objects.create(prompt="old", closes_at=closes)
        resp = send(api_client, "patch", f"{URL}{wall.id}/", headers, {"prompt": "new"})
        assert resp.json()["prompt"] == "new"
        wall.refresh_from_db()
        assert wall.closes_at == closes

    def test_patch_null_reopens(self, api_client, headers):
        wall = IdeaWall.objects.create(prompt="p", closes_at=timezone.now())
        resp = send(api_client, "patch", f"{URL}{wall.id}/", headers, {"closes_at": None})
        assert resp.json()["is_open"] is True

    def test_patch_unknown_404(self, api_client, headers):
        resp = send(api_client, "patch", f"{URL}{uuid.uuid4()}/", headers, {"prompt": "x"})
        assert resp.status_code == 404

    def test_close_now_is_idempotent(self, api_client, headers):
        wall = IdeaWall.objects.create(prompt="p")
        assert (
            send(api_client, "post", f"{URL}{wall.id}/close/", headers).json()["is_open"] is False
        )
        wall.refresh_from_db()
        first = wall.closes_at
        send(api_client, "post", f"{URL}{wall.id}/close/", headers)
        wall.refresh_from_db()
        assert wall.closes_at == first


@pytest.mark.django_db
class TestList:
    def test_counts_and_invites(self, api_client, headers):
        wall = IdeaWall.objects.create(prompt="p")
        WallNote.objects.create(wall=wall, body="a")
        WallNote.objects.create(wall=wall, body="b", hidden_at=timezone.now())
        person = make_user(first_name="Sam", last_name="Lee")
        role = Role.objects.create(name="event planners")
        wall.invited_users.add(person)
        wall.invited_roles.add(role)
        (row,) = send(api_client, "get", URL, headers).json()
        assert (row["note_count"], row["hidden_count"]) == (1, 1)
        assert [p["full_name"] for p in row["invited_users"]] == ["Sam Lee"]
        assert row["invited_role_ids"] == [str(role.id)]

    def test_constant_queries(self, api_client, headers):
        def grow(n):
            for _ in range(n):
                wall = IdeaWall.objects.create(prompt="p")
                wall.invited_users.add(make_user())
                WallNote.objects.create(wall=wall, body="b")

        assert_constant_queries(api_client, URL, grow, headers)


def invited_ids(wall):
    return set(Notification.objects.filter(idea_wall=wall).values_list("recipient_id", flat=True))


@pytest.mark.django_db
class TestInvites:
    def put(self, client, wall, headers, users=(), roles=()):
        payload = {"user_ids": [str(u.id) for u in users], "role_ids": [str(r.id) for r in roles]}
        return send(client, "put", f"{URL}{wall.id}/invites/", headers, payload)

    def test_notifies_only_newly_added(
        self, api_client, admin, headers, django_capture_on_commit_callbacks
    ):
        wall = IdeaWall.objects.create(prompt="p")
        holder, direct = make_user(), make_user()
        role = Role.objects.create(name="event planners")
        holder.roles.add(role)
        with django_capture_on_commit_callbacks(execute=True):
            resp = self.put(api_client, wall, headers, users=[direct, admin], roles=[role])
        assert resp.status_code == 200
        assert invited_ids(wall) == {holder.id, direct.id}
        with django_capture_on_commit_callbacks(execute=True):
            self.put(api_client, wall, headers, users=[direct, admin], roles=[role])
        assert Notification.objects.filter(idea_wall=wall).count() == 2

    def test_readded_person_not_renotified(
        self, api_client, headers, django_capture_on_commit_callbacks
    ):
        wall = IdeaWall.objects.create(prompt="p")
        person = make_user()
        for users in ([person], [], [person]):
            with django_capture_on_commit_callbacks(execute=True):
                self.put(api_client, wall, headers, users=users)
        assert Notification.objects.filter(idea_wall=wall).count() == 1
        assert list(wall.invited_users.all()) == [person]

    def test_limited_user_400(self, api_client, headers):
        wall = IdeaWall.objects.create(prompt="p")
        limited = make_user(membership_status=MembershipStatus.TENTATIVE)
        resp = self.put(api_client, wall, headers, users=[limited])
        assert_error_code(resp, Code.IdeaWall.INVITEE_NOT_ELIGIBLE, "user_ids")

    def test_unknown_role_400(self, api_client, headers):
        wall = IdeaWall.objects.create(prompt="p")
        payload = {"user_ids": [], "role_ids": [str(uuid.uuid4())]}
        resp = send(api_client, "put", f"{URL}{wall.id}/invites/", headers, payload)
        assert_error_code(resp, Code.IdeaWall.ROLE_NOT_FOUND, "role_ids")

    def test_audit_holds_ids(self, api_client, headers, django_capture_on_commit_callbacks):
        wall = IdeaWall.objects.create(prompt="p")
        person = make_user(first_name="Sam")
        with django_capture_on_commit_callbacks(execute=True):
            self.put(api_client, wall, headers, users=[person])
        details = AuditLogEntry.objects.get(action="idea_wall_invites_updated").details
        assert details["users"] == {"added": [str(person.id)], "removed": []}
        assert "Sam" not in str(details)
