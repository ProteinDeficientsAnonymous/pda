import json
import logging
from datetime import timedelta

import pytest
from audit.models import AuditLogEntry
from community.models import IdeaWall, WallNote, WallVote
from community.validation import Code
from django.utils import timezone
from users.roles import Role

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for
from tests._users import make_user


@pytest.fixture
def request_logs(caplog, monkeypatch):
    monkeypatch.setattr(logging.getLogger("pda"), "propagate", True)
    caplog.set_level(logging.DEBUG)
    return caplog


def _user_ids(request_logs):
    lines = [r for r in request_logs.records if r.name == "pda.middleware"]
    assert lines
    return [getattr(r, "user_id", "missing") for r in lines]


@pytest.fixture
def member():
    return make_user()


@pytest.fixture
def headers(member):
    return auth_headers_for(member)


@pytest.fixture
def wall(member):
    wall = IdeaWall.objects.create(prompt="p")
    wall.invited_users.add(member)
    return wall


def post_note(client, wall, headers, payload):
    url = f"/api/community/suggestions/walls/{wall.id}/notes/"
    return client.post(url, data=json.dumps(payload), content_type="application/json", **headers)


def vote(client, note, headers, *, method="post"):
    url = f"/api/community/suggestions/walls/notes/{note.id}/vote/"
    return getattr(client, method)(url, **headers)


def close(wall):
    wall.closes_at = timezone.now() - timedelta(minutes=1)
    wall.save()


@pytest.mark.django_db
class TestPostNote:
    def test_named_note_by_default(
        self, api_client, member, wall, headers, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            resp = post_note(api_client, wall, headers, {"body": " good idea "})
        assert resp.status_code == 201
        assert resp.json()["vote_count"] == 0
        stored = WallNote.objects.get()
        assert (stored.author_id, stored.body) == (member.id, "good idea")
        assert AuditLogEntry.objects.get(action="wall_note_posted").actor_id == member.id

    def test_anonymous_note_leaves_no_attributed_audit_row(
        self, api_client, wall, headers, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            resp = post_note(api_client, wall, headers, {"body": "hi", "anonymous": True})
        assert resp.status_code == 201
        assert resp.json()["author_name"] is None
        assert WallNote.objects.get().author_id is None
        entry = AuditLogEntry.objects.get(action="wall_note_posted")
        assert (entry.actor_id, entry.actor_label, entry.ip_address) == (None, "anonymous", None)
        assert entry.target_id == str(wall.id)

    def test_closed_wall_rejected(self, api_client, wall, headers):
        close(wall)
        resp = post_note(api_client, wall, headers, {"body": "hi"})
        assert resp.status_code == 400
        assert_error_code(resp, Code.IdeaWall.CLOSED)

    def test_blank_body_rejected(self, api_client, wall, headers):
        resp = post_note(api_client, wall, headers, {"body": "   "})
        assert_error_code(resp, Code.IdeaWall.NOTE_BODY_REQUIRED)
        assert not WallNote.objects.exists()

    def test_body_over_limit_rejected(self, api_client, wall, headers):
        resp = post_note(api_client, wall, headers, {"body": "x" * 501})
        assert_error_code(resp, Code.IdeaWall.NOTE_BODY_TOO_LONG)

    def test_outsider_gets_404(self, api_client, wall):
        resp = post_note(api_client, wall, auth_headers_for(make_user()), {"body": "hi"})
        assert resp.status_code == 404
        assert not WallNote.objects.exists()

    def test_anonymous_paths_log_no_user(self, api_client, wall, headers, request_logs):
        for payload in (
            {"body": "hi", "anonymous": True},
            {"body": "   ", "anonymous": True},
            {"body": "hi", "anonymous": "yes"},
        ):
            post_note(api_client, wall, headers, payload)
        assert _user_ids(request_logs) == [None, None, None]

    def test_named_post_logs_user(self, api_client, member, wall, headers, request_logs):
        post_note(api_client, wall, headers, {"body": "hi"})
        assert _user_ids(request_logs) == [str(member.pk)]


@pytest.mark.django_db
class TestVote:
    def test_toggle(self, api_client, wall, headers):
        note = WallNote.objects.create(wall=wall, body="b")
        assert vote(api_client, note, headers).json() == {"vote_count": 1, "voted_by_me": True}
        assert vote(api_client, note, headers).json()["vote_count"] == 1
        removed = vote(api_client, note, headers, method="delete").json()
        assert removed == {"vote_count": 0, "voted_by_me": False}

    def test_own_note_allowed(self, api_client, member, wall, headers):
        note = WallNote.objects.create(wall=wall, body="b", author=member)
        assert vote(api_client, note, headers).status_code == 200

    def test_closed_wall_rejected(self, api_client, wall, headers):
        note = WallNote.objects.create(wall=wall, body="b")
        close(wall)
        assert_error_code(vote(api_client, note, headers), Code.IdeaWall.CLOSED)
        assert not WallVote.objects.exists()

    def test_hidden_note_404_for_member(self, api_client, wall, headers):
        note = WallNote.objects.create(wall=wall, body="b", hidden_at=timezone.now())
        assert vote(api_client, note, headers).status_code == 404

    def test_outsider_404(self, api_client, wall):
        note = WallNote.objects.create(wall=wall, body="b")
        assert vote(api_client, note, auth_headers_for(make_user())).status_code == 404

    def test_vote_logs_no_user(self, api_client, wall, headers, request_logs):
        note = WallNote.objects.create(wall=wall, body="b")
        vote(api_client, note, headers)
        vote(api_client, note, headers, method="delete")
        assert _user_ids(request_logs) == [None, None]


@pytest.mark.django_db
class TestHasIdeaWalls:
    def me(self, client, user) -> bool:
        return client.get("/api/auth/me/", **auth_headers_for(user)).json()["has_idea_walls"]

    def test_true_when_invited(self, api_client, member, wall):
        assert self.me(api_client, member) is True

    def test_false_after_role_removed(self, api_client, member):
        role = Role.objects.create(name="event planners")
        member.roles.add(role)
        IdeaWall.objects.create(prompt="p").invited_roles.add(role)
        assert self.me(api_client, member) is True
        member.roles.remove(role)
        assert self.me(api_client, member) is False

    def test_false_for_outsider(self, api_client, wall):
        assert self.me(api_client, make_user()) is False
