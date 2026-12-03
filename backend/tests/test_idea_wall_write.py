import json
import logging
from datetime import timedelta

import pytest
from audit.models import AuditLogEntry
from community.models import IdeaWall, WallNote
from community.validation import Code
from django.utils import timezone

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
