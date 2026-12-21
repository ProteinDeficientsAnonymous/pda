from datetime import timedelta

import pytest
from audit.models import AuditLogEntry
from community.models import Recap, RecapItem, Suggestion, SuggestionQuestion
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


def _item_url(question, suffix=""):
    return f"{URL}{question.id}/{suffix}"


@pytest.mark.django_db
def test_patch_text_only_leaves_closes_at(
    api_client, admin_headers, django_capture_on_commit_callbacks
):
    closes = timezone.now() + timedelta(days=2)
    q = SuggestionQuestion.objects.create(text="old", closes_at=closes)
    with django_capture_on_commit_callbacks(execute=True):
        resp = api_client.patch(
            _item_url(q),
            {"text": "  new  "},
            content_type="application/json",
            **admin_headers,
        )
    assert resp.status_code == 200
    assert resp.json()["text"] == "new"
    q.refresh_from_db()
    assert q.closes_at == closes
    assert AuditLogEntry.objects.filter(action="suggestion_question_updated").count() == 1


@pytest.mark.django_db
def test_patch_null_closes_at_reopens(api_client, admin_headers):
    q = SuggestionQuestion.objects.create(text="q", closes_at=timezone.now() - timedelta(days=1))
    resp = api_client.patch(
        _item_url(q), {"closes_at": None}, content_type="application/json", **admin_headers
    )
    assert resp.status_code == 200
    assert resp.json()["is_open"] is True
    q.refresh_from_db()
    assert q.closes_at is None


@pytest.mark.django_db
def test_patch_past_closes_at_closes(api_client, admin_headers):
    q = SuggestionQuestion.objects.create(text="q")
    past = (timezone.now() - timedelta(hours=1)).isoformat()
    resp = api_client.patch(
        _item_url(q), {"closes_at": past}, content_type="application/json", **admin_headers
    )
    assert resp.status_code == 200
    assert resp.json()["is_open"] is False


@pytest.mark.django_db
def test_close_sets_closed_and_is_idempotent(
    api_client, admin_headers, django_capture_on_commit_callbacks
):
    q = SuggestionQuestion.objects.create(text="q")
    with django_capture_on_commit_callbacks(execute=True):
        first = api_client.post(_item_url(q, "close/"), **admin_headers)
    assert first.status_code == 200
    assert first.json()["is_open"] is False
    q.refresh_from_db()
    first_closes = q.closes_at
    assert first_closes is not None
    second = api_client.post(_item_url(q, "close/"), **admin_headers)
    assert second.status_code == 200
    q.refresh_from_db()
    assert q.closes_at == first_closes
    assert AuditLogEntry.objects.filter(action="suggestion_question_closed").count() == 1


@pytest.mark.django_db
def test_patch_and_close_unknown_id_is_404(api_client, admin_headers):
    bad = f"{URL}00000000-0000-0000-0000-000000000000/"
    resp = api_client.patch(bad, {"text": "x"}, content_type="application/json", **admin_headers)
    assert resp.status_code == 404
    assert_error_code(resp, Code.Suggestion.QUESTION_NOT_FOUND)
    assert api_client.post(bad + "close/", **admin_headers).status_code == 404


@pytest.mark.django_db
def test_patch_and_close_member_is_403(api_client):
    q = SuggestionQuestion.objects.create(text="q")
    headers = auth_headers_for(make_user())
    resp = api_client.patch(_item_url(q), {"text": "x"}, content_type="application/json", **headers)
    assert resp.status_code == 403
    assert api_client.post(_item_url(q, "close/"), **headers).status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize("body", [{"text": None}, {}, {"closes_at": "2030-01-05T17:00:00"}])
def test_patch_invalid_body_is_422(api_client, admin_headers, body):
    q = SuggestionQuestion.objects.create(text="keep")
    resp = api_client.patch(_item_url(q), body, content_type="application/json", **admin_headers)
    assert resp.status_code == 422
    q.refresh_from_db()
    assert q.text == "keep"
    assert not AuditLogEntry.objects.filter(action="suggestion_question_updated").exists()


@pytest.mark.django_db
def test_list_includes_recap_or_null_with_constant_queries(api_client, admin_headers):
    def grow(n):
        for i in range(n):
            q = SuggestionQuestion.objects.create(
                text=f"q{i}", closes_at=timezone.now() - timedelta(days=1)
            )
            if i % 2:
                recap = Recap.objects.create(question=q, intro="hi")
                RecapItem.objects.create(recap=recap, text="x", status="done", display_order=0)

    assert_constant_queries(api_client, URL, grow, admin_headers)
    rows = api_client.get(URL, **admin_headers).json()
    with_recap = [r for r in rows if r["recap"]]
    assert with_recap and len(with_recap) < len(rows)
    assert with_recap[0]["recap"]["items"] == [{"text": "x", "status": "done"}]
    assert with_recap[0]["recap"]["question_text"] == with_recap[0]["text"]
