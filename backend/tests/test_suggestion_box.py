from datetime import timedelta

import pytest
from community.models import SuggestionQuestion
from django.utils import timezone
from users.models import MembershipStatus

from tests._auth import auth_headers_for
from tests._users import make_user

URL = "/api/community/suggestions/box/"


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
