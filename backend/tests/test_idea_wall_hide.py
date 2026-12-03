import uuid

import pytest
from audit.models import AuditLogEntry
from community.models import IdeaWall, WallNote
from community.validation import Code
from django.utils import timezone
from users.permissions import PermissionKey

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for
from tests._users import make_user

URL = "/api/community/suggestions/admin/walls/notes/"


@pytest.fixture
def admin():
    return make_user(PermissionKey.MANAGE_SUGGESTIONS)


@pytest.fixture
def note():
    author = make_user(first_name="Sam")
    return WallNote.objects.create(
        wall=IdeaWall.objects.create(prompt="p"), body="b", author=author
    )


def act(client, note_id, action, user):
    return client.post(f"{URL}{note_id}/{action}/", **auth_headers_for(user))


@pytest.mark.django_db
class TestHide:
    def test_hide_records_actor_id(self, api_client, admin, note):
        assert act(api_client, note.id, "hide", admin).status_code == 204
        note.refresh_from_db()
        assert note.hidden_at is not None
        assert note.hidden_by_id == admin.id

    def test_hide_twice_keeps_first(self, api_client, admin, note):
        act(api_client, note.id, "hide", admin)
        note.refresh_from_db()
        first = note.hidden_at
        act(api_client, note.id, "hide", make_user(PermissionKey.MANAGE_SUGGESTIONS))
        note.refresh_from_db()
        assert (note.hidden_at, note.hidden_by_id) == (first, admin.id)

    def test_unhide_clears(self, api_client, admin, note):
        WallNote.objects.filter(pk=note.pk).update(hidden_at=timezone.now(), hidden_by=admin)
        assert act(api_client, note.id, "unhide", admin).status_code == 204
        note.refresh_from_db()
        assert (note.hidden_at, note.hidden_by_id) == (None, None)

    def test_member_403(self, api_client, note):
        assert act(api_client, note.id, "hide", make_user()).status_code == 403
        note.refresh_from_db()
        assert note.hidden_at is None

    def test_unknown_note_404(self, api_client, admin):
        resp = act(api_client, uuid.uuid4(), "hide", admin)
        assert_error_code(resp, Code.IdeaWall.NOTE_NOT_FOUND)

    def test_audit_names_no_author(
        self, api_client, admin, note, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            act(api_client, note.id, "hide", admin)
        entry = AuditLogEntry.objects.get(action="wall_note_hidden")
        assert (entry.target_type, entry.target_id) == ("idea_wall", str(note.wall_id))
        assert entry.details["note_id"] == str(note.id)
        assert str(note.author_id) not in str(entry.details)
        assert "Sam" not in str(entry.details)

    def test_anonymous_note_audit_has_no_note_id(
        self, api_client, admin, django_capture_on_commit_callbacks
    ):
        anon = WallNote.objects.create(wall=IdeaWall.objects.create(prompt="p"), body="b")
        with django_capture_on_commit_callbacks(execute=True):
            act(api_client, anon.id, "hide", admin)
            act(api_client, anon.id, "unhide", admin)
        for action in ("wall_note_hidden", "wall_note_unhidden"):
            entry = AuditLogEntry.objects.get(action=action)
            assert entry.target_id == str(anon.wall_id)
            assert str(anon.id) not in str(entry.details)
