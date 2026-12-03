import json
from datetime import timedelta

import pytest
from audit.models import AuditLogEntry
from community.models import IdeaWall, WallNote
from community.validation import Code
from django.utils import timezone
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
    def test_member_403(self, api_client):
        IdeaWall.objects.create(prompt="secret plans")
        member = auth_headers_for(make_user())
        resp = send(api_client, "get", URL, member)
        assert resp.status_code == 403
        assert b"secret plans" not in resp.content
        assert send(api_client, "post", URL, member, {"prompt": "p"}).status_code == 403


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
