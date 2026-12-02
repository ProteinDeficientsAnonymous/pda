from datetime import timedelta

import pytest
from audit.models import AuditLogEntry
from community.models import Suggestion, SuggestionQuestion
from community.validation import Code
from django.utils import timezone
from users.permissions import PermissionKey

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for
from tests._query_counts import assert_constant_queries
from tests._users import make_user

URL = "/api/community/suggestions/admin/questions/"


@pytest.fixture
def admin():
    return make_user(PermissionKey.MANAGE_SUGGESTIONS)


@pytest.fixture
def admin_headers(admin):
    return auth_headers_for(admin)


@pytest.mark.django_db
def test_unauthenticated_is_401(api_client):
    assert api_client.get(URL).status_code == 401
    assert api_client.post(URL, {"text": "q"}, content_type="application/json").status_code == 401


@pytest.mark.django_db
def test_plain_member_is_403(api_client):
    headers = auth_headers_for(make_user())
    assert api_client.get(URL, **headers).status_code == 403
    resp = api_client.post(URL, {"text": "q"}, content_type="application/json", **headers)
    assert resp.status_code == 403
    assert_error_code(resp, Code.Perm.DENIED)


@pytest.mark.django_db
def test_list_orders_open_then_closed_with_counts(api_client, admin_headers):
    now = timezone.now()
    soon = SuggestionQuestion.objects.create(text="soon", closes_at=now + timedelta(days=1))
    SuggestionQuestion.objects.create(text="later", closes_at=now + timedelta(days=5))
    SuggestionQuestion.objects.create(text="no close")
    SuggestionQuestion.objects.create(text="old", closes_at=now - timedelta(days=5))
    SuggestionQuestion.objects.create(text="recent", closes_at=now - timedelta(days=1))
    Suggestion.objects.bulk_create([Suggestion(body="a", question=soon) for _ in range(2)])

    rows = api_client.get(URL, **admin_headers).json()

    assert [r["text"] for r in rows] == ["soon", "later", "no close", "recent", "old"]
    assert [r["is_open"] for r in rows] == [True, True, True, False, False]
    assert {r["id"]: r["suggestion_count"] for r in rows}[str(soon.id)] == 2


@pytest.mark.django_db
def test_list_is_constant_queries(api_client, admin_headers):
    def grow(n: int) -> None:
        for _ in range(n):
            q = SuggestionQuestion.objects.create(text="q")
            Suggestion.objects.create(body="b", question=q)

    assert_constant_queries(api_client, URL, grow, admin_headers)


@pytest.mark.django_db
def test_create_sets_creator_and_audits(
    api_client, admin, admin_headers, django_capture_on_commit_callbacks
):
    closes = (timezone.now() + timedelta(days=3)).isoformat()
    with django_capture_on_commit_callbacks(execute=True):
        resp = api_client.post(
            URL,
            {"text": "  what next?  ", "closes_at": closes},
            content_type="application/json",
            **admin_headers,
        )
    assert resp.status_code == 201
    body = resp.json()
    assert body["text"] == "what next?"
    assert body["is_open"] is True
    assert body["suggestion_count"] == 0
    question = SuggestionQuestion.objects.get(id=body["id"])
    assert question.created_by == admin
    entry = AuditLogEntry.objects.get(action="suggestion_question_created")
    assert entry.target_type == "suggestion_question"
    assert entry.target_id == str(question.id)


@pytest.mark.django_db
def test_create_past_closes_at_is_400(api_client, admin_headers):
    past = (timezone.now() - timedelta(minutes=1)).isoformat()
    resp = api_client.post(
        URL, {"text": "q", "closes_at": past}, content_type="application/json", **admin_headers
    )
    assert resp.status_code == 400
    assert_error_code(resp, Code.Suggestion.CLOSES_AT_PAST)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "payload",
    [{"text": "x" * 301}, {"text": "   "}, {"text": "q", "closes_at": "2099-12-05T10:00:00"}],
)
def test_create_invalid_payload_is_422(api_client, admin_headers, payload):
    resp = api_client.post(URL, payload, content_type="application/json", **admin_headers)
    assert resp.status_code == 422
