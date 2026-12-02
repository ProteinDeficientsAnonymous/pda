import logging
import uuid
from datetime import timedelta

import pytest
from audit.models import AuditLogEntry
from community.models import Recap, RecapItem, Suggestion, SuggestionQuestion
from community.validation import Code
from django.utils import timezone
from users.models import MembershipStatus

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for
from tests._query_counts import assert_constant_queries
from tests._users import make_user

URL = "/api/community/suggestions/box/"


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
def headers():
    return auth_headers_for(make_user())


@pytest.mark.django_db
class TestGetBox:
    def test_unauthenticated_401(self, api_client):
        assert api_client.get(URL).status_code == 401

    def test_lists_only_open_questions_in_order(self, api_client, headers):
        now = timezone.now()
        SuggestionQuestion.objects.create(text="later", closes_at=now + timedelta(days=5))
        SuggestionQuestion.objects.create(text="old", closes_at=now - timedelta(days=1))
        SuggestionQuestion.objects.create(text="no close")
        SuggestionQuestion.objects.create(text="soon", closes_at=now + timedelta(days=1))
        resp = api_client.get(URL, **headers)
        assert resp.status_code == 200
        assert [q["text"] for q in resp.json()["questions"]] == ["soon", "later", "no close"]
        assert set(resp.json()["questions"][0]) == {"id", "text", "closes_at"}

    def test_limited_user_can_read(self, api_client):
        user = make_user(membership_status=MembershipStatus.TENTATIVE)
        assert api_client.get(URL, **auth_headers_for(user)).status_code == 200


def _recap(question, intro="thanks"):
    recap = Recap.objects.create(question=question, intro=intro)
    RecapItem.objects.create(recap=recap, text="done", status="done", display_order=0)
    return recap


@pytest.mark.django_db
class TestBoxRecaps:
    def test_shows_recap_of_closed_question(self, api_client, headers):
        q = SuggestionQuestion.objects.create(
            text="old", closes_at=timezone.now() - timedelta(days=1)
        )
        _recap(q)
        recaps = api_client.get(URL, **headers).json()["recaps"]
        assert [r["question_text"] for r in recaps] == ["old"]
        assert recaps[0]["items"] == [{"text": "done", "status": "done"}]

    def test_reopened_question_hides_recap(self, api_client, headers):
        q = SuggestionQuestion.objects.create(
            text="old", closes_at=timezone.now() - timedelta(days=1)
        )
        _recap(q)
        q.closes_at = timezone.now() + timedelta(days=1)
        q.save()
        assert api_client.get(URL, **headers).json()["recaps"] == []

    def test_recaps_newest_first_and_constant_queries(self, api_client, headers):
        def grow(n):
            for i in range(n):
                q = SuggestionQuestion.objects.create(
                    text=f"q{i}", closes_at=timezone.now() - timedelta(days=1)
                )
                _recap(q)

        assert_constant_queries(api_client, URL, grow, headers)
        posted = [r["posted_at"] for r in api_client.get(URL, **headers).json()["recaps"]]
        assert posted == sorted(posted, reverse=True)


def _post(api_client, headers, payload):
    return api_client.post(URL, payload, content_type="application/json", **headers)


@pytest.mark.django_db
class TestSubmit:
    def test_unauthenticated_401(self, api_client):
        assert _post(api_client, {}, {"body": "hi"}).status_code == 401

    def test_anonymous_submit_stores_no_author(self, api_client, headers):
        question = SuggestionQuestion.objects.create(text="q")
        resp = _post(api_client, headers, {"body": "hello", "question_id": str(question.id)})
        assert resp.status_code == 201
        stored = Suggestion.objects.get()
        assert stored.author_id is None
        assert stored.question_id == question.id
        assert stored.body == "hello"

    def test_anonymous_defaults_true(self, api_client, headers):
        _post(api_client, headers, {"body": "hello"})
        assert Suggestion.objects.get().author_id is None

    def test_anonymous_submit_leaves_no_attributed_audit_row(
        self, api_client, headers, django_capture_on_commit_callbacks
    ):
        question = SuggestionQuestion.objects.create(text="q")
        with django_capture_on_commit_callbacks(execute=True):
            resp = _post(api_client, headers, {"body": "hi", "question_id": str(question.id)})
        assert resp.status_code == 201
        entry = AuditLogEntry.objects.get(action="suggestion_submitted")
        assert entry.actor_id is None
        assert entry.actor_label == "anonymous"
        assert entry.ip_address is None
        assert entry.target_id == str(question.id)
        assert str(Suggestion.objects.get().id) not in str(entry.details)

    def test_questionless_audit_target_is_blank(
        self, api_client, headers, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            _post(api_client, headers, {"body": "hi"})
        assert AuditLogEntry.objects.get(action="suggestion_submitted").target_id == ""

    def test_named_submit_records_author_and_actor(
        self, api_client, django_capture_on_commit_callbacks
    ):
        user = make_user()
        with django_capture_on_commit_callbacks(execute=True):
            resp = _post(api_client, auth_headers_for(user), {"body": "hi", "anonymous": False})
        assert resp.status_code == 201
        assert Suggestion.objects.get().author_id == user.pk
        assert AuditLogEntry.objects.get(action="suggestion_submitted").actor_id == user.pk

    def test_blank_body_rejected_without_actor_in_audit(
        self, api_client, headers, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            resp = _post(api_client, headers, {"body": "   "})
        assert resp.status_code == 400
        assert_error_code(resp, Code.Suggestion.BODY_REQUIRED)
        assert not Suggestion.objects.exists()
        assert not AuditLogEntry.objects.exclude(actor_id=None).exists()

    def test_closed_question_rejected_without_actor_in_audit(
        self, api_client, headers, django_capture_on_commit_callbacks
    ):
        question = SuggestionQuestion.objects.create(
            text="q", closes_at=timezone.now() - timedelta(minutes=1)
        )
        with django_capture_on_commit_callbacks(execute=True):
            resp = _post(api_client, headers, {"body": "hi", "question_id": str(question.id)})
        assert resp.status_code == 400
        assert_error_code(resp, Code.Suggestion.QUESTION_CLOSED)
        assert not Suggestion.objects.exists()
        assert not AuditLogEntry.objects.exclude(actor_id=None).exists()

    def test_unknown_question_404(self, api_client, headers):
        resp = _post(api_client, headers, {"body": "hi", "question_id": str(uuid.uuid4())})
        assert resp.status_code == 404
        assert_error_code(resp, Code.Suggestion.QUESTION_NOT_FOUND)

    def test_body_over_limit_rejected(self, api_client, headers):
        resp = _post(api_client, headers, {"body": "x" * 2001})
        assert resp.status_code == 400
        assert_error_code(resp, Code.Suggestion.BODY_TOO_LONG)
        assert not Suggestion.objects.exists()

    def test_limited_user_can_submit(self, api_client):
        user = make_user(membership_status=MembershipStatus.TENTATIVE)
        assert _post(api_client, auth_headers_for(user), {"body": "hi"}).status_code == 201


@pytest.mark.django_db
class TestRequestLogs:
    def test_get_logs_no_user(self, api_client, headers, request_logs):
        api_client.get(URL, **headers)
        assert _user_ids(request_logs) == [None]

    def test_anonymous_paths_log_no_user(self, api_client, headers, request_logs):
        closed = SuggestionQuestion.objects.create(
            text="q", closes_at=timezone.now() - timedelta(minutes=1)
        )
        open_q = SuggestionQuestion.objects.create(text="open")
        for payload in (
            {"body": "hi", "question_id": str(open_q.id)},
            {"body": "   "},
            {"body": "x" * 2001},
            {"body": "hi", "question_id": str(closed.id)},
            {"body": "hi", "question_id": str(uuid.uuid4())},
            {"body": "hi", "question_id": "not-a-uuid"},
            {"body": "hi", "anonymous": "false"},
        ):
            _post(api_client, headers, payload)
        ids = _user_ids(request_logs)
        assert len(ids) == 7
        assert all(i is None for i in ids)

    def test_named_submit_logs_user(self, api_client, request_logs):
        user = make_user()
        _post(api_client, auth_headers_for(user), {"body": "hi", "anonymous": False})
        assert _user_ids(request_logs) == [str(user.pk)]
