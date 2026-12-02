import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from community.models import Suggestion, SuggestionQuestion
from community.validation import Code
from users.permissions import PermissionKey

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for
from tests._query_counts import assert_constant_queries
from tests._users import make_user

URL = "/api/community/suggestions/admin/inbox/"
NY = ZoneInfo("America/New_York")


@pytest.fixture
def admin():
    return make_user(PermissionKey.MANAGE_SUGGESTIONS)


@pytest.fixture
def admin_headers(admin):
    return auth_headers_for(admin)


def make_suggestion(body="b", *, created_at=None, **fields) -> Suggestion:
    s = Suggestion.objects.create(body=body, **fields)
    if created_at is not None:
        Suggestion.objects.filter(pk=s.pk).update(created_at=created_at)
    return s


@pytest.mark.django_db
def test_unauthenticated_is_401(api_client):
    assert api_client.get(URL).status_code == 401


@pytest.mark.django_db
def test_plain_member_is_403(api_client):
    resp = api_client.get(URL, **auth_headers_for(make_user()))
    assert resp.status_code == 403
    assert_error_code(resp, Code.Perm.DENIED)


@pytest.mark.django_db
def test_filters_all_plain_and_question(api_client, admin_headers):
    q = SuggestionQuestion.objects.create(text="what next?")
    plain = make_suggestion("plain")
    asked = make_suggestion("asked", question=q)

    def ids(qs: str) -> set[str]:
        resp = api_client.get(URL + qs, **admin_headers)
        assert resp.status_code == 200
        return {r["id"] for r in resp.json()}

    assert ids("") == {str(plain.id), str(asked.id)}
    assert ids("?question_id=plain") == {str(plain.id)}
    assert ids(f"?question_id={q.id}") == {str(asked.id)}


@pytest.mark.django_db
@pytest.mark.parametrize("value", ["not-a-uuid", "00000000-0000-4000-8000-000000000000"])
def test_bad_or_unknown_question_id_is_404(api_client, admin_headers, value):
    resp = api_client.get(f"{URL}?question_id={value}", **admin_headers)
    assert resp.status_code == 404
    assert_error_code(resp, Code.Suggestion.QUESTION_NOT_FOUND)


@pytest.mark.django_db
def test_named_row_has_name_and_exact_time(api_client, admin_headers):
    author = make_user(first_name="Sam", last_name="Lee")
    when = datetime(2026, 3, 3, 15, 45, 12, tzinfo=NY)
    make_suggestion(author=author, created_at=when)

    row = api_client.get(URL, **admin_headers).json()[0]

    assert row["author_name"] == "Sam Lee"
    assert datetime.fromisoformat(row["created_at"]) == when


@pytest.mark.django_db
def test_anonymous_row_has_day_only_time_and_no_name(api_client, admin_headers):
    q = SuggestionQuestion.objects.create(text="what next?")
    make_suggestion(question=q, created_at=datetime(2026, 3, 3, 15, 45, 12, tzinfo=NY))

    row = api_client.get(URL, **admin_headers).json()[0]

    assert row["author_name"] is None
    assert row["question_text"] == "what next?"
    assert datetime.fromisoformat(row["created_at"]) == datetime(2026, 3, 3, tzinfo=NY)


@pytest.mark.django_db
def test_order_within_a_day_is_by_id_not_time(api_client, admin_headers):
    author = make_user()
    day = datetime(2026, 3, 3, tzinfo=NY)
    ids = sorted(uuid.uuid4() for _ in range(3))
    # same NY day; exact time would give the reverse of id order, and 23:30 NY is already the next UTC day
    for sid, hour, minute, who in [
        (ids[0], 9, 0, author),
        (ids[1], 20, 0, None),
        (ids[2], 23, 30, author),
    ]:
        Suggestion.objects.create(id=sid, body="x", author=who)
        Suggestion.objects.filter(pk=sid).update(created_at=day.replace(hour=hour, minute=minute))
    older = make_suggestion("old", created_at=day.replace(day=2, hour=23))

    got = [r["id"] for r in api_client.get(URL, **admin_headers).json()]

    assert got == [str(i) for i in ids] + [str(older.id)]


@pytest.mark.django_db
def test_inbox_is_constant_queries(api_client, admin_headers):
    def grow(n: int) -> None:
        for _ in range(n):
            q = SuggestionQuestion.objects.create(text="q")
            Suggestion.objects.create(body="b", question=q, author=make_user())

    assert_constant_queries(api_client, URL, grow, admin_headers)
