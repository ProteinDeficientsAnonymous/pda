from datetime import timedelta
from uuid import uuid4

import pytest
from audit.models import AuditLogEntry
from community.models import Recap, SuggestionQuestion
from community.validation import Code
from django.utils import timezone
from users.permissions import PermissionKey

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for
from tests._users import make_user

URL = "/api/community/suggestions/admin/recaps/"


@pytest.fixture
def admin():
    return make_user(PermissionKey.MANAGE_SUGGESTIONS)


@pytest.fixture
def closed_question():
    return SuggestionQuestion.objects.create(
        text="what next?", closes_at=timezone.now() - timedelta(days=1)
    )


def put(api_client, headers, question, items=None, intro="thanks all"):
    body = {
        "question_id": str(question.id),
        "intro": intro,
        "items": [{"text": "a", "status": "thinking"}] if items is None else items,
    }
    return api_client.put(URL, body, content_type="application/json", **headers)


@pytest.mark.django_db
def test_creates_recap(api_client, admin, closed_question, django_capture_on_commit_callbacks):
    items = [{"text": "a", "status": "thinking"}, {"text": "b", "status": "done"}]
    with django_capture_on_commit_callbacks(execute=True):
        resp = put(api_client, auth_headers_for(admin), closed_question, items)

    assert resp.status_code == 200
    data = resp.json()
    assert data["question_text"] == "what next?"
    assert data["intro"] == "thanks all"
    assert data["items"] == items
    recap = Recap.objects.get(question=closed_question)
    assert recap.posted_by_id == admin.id
    assert AuditLogEntry.objects.filter(action="suggestion_recap_saved").exists()


@pytest.mark.django_db
def test_re_put_replaces_items_and_keeps_posted_at(api_client, admin, closed_question):
    headers = auth_headers_for(admin)
    put(api_client, headers, closed_question)
    first = Recap.objects.get(question=closed_question)

    resp = put(api_client, headers, closed_question, [{"text": "z", "status": "trying"}], "new")

    assert resp.json()["items"] == [{"text": "z", "status": "trying"}]
    again = Recap.objects.get(question=closed_question)
    assert again.id == first.id
    assert again.posted_at == first.posted_at
    assert again.intro == "new"
    assert again.items.count() == 1


@pytest.mark.django_db
def test_open_question_rejected(api_client, admin):
    q = SuggestionQuestion.objects.create(text="open")
    resp = put(api_client, auth_headers_for(admin), q)
    assert resp.status_code == 400
    assert_error_code(resp, Code.Suggestion.RECAP_TARGET_OPEN)


@pytest.mark.django_db
def test_unknown_question_404(api_client, admin, closed_question):
    headers = auth_headers_for(admin)
    closed_question.id = uuid4()
    assert put(api_client, headers, closed_question).status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize(
    "items",
    [[], [{"text": "a", "status": "nope"}], [{"text": "  ", "status": "done"}]],
)
def test_invalid_items_422(api_client, admin, closed_question, items):
    assert put(api_client, auth_headers_for(admin), closed_question, items).status_code == 422


@pytest.mark.django_db
def test_member_is_403(api_client, closed_question):
    resp = put(api_client, auth_headers_for(make_user()), closed_question)
    assert resp.status_code == 403
    assert_error_code(resp, Code.Perm.DENIED)
