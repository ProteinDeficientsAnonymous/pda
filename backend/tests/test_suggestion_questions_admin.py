from datetime import timedelta

import pytest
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


@pytest.mark.django_db
def test_plain_member_is_403(api_client):
    headers = auth_headers_for(make_user())
    resp = api_client.get(URL, **headers)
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
