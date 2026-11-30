from datetime import timedelta

import pytest
from community.models import SuggestionQuestion
from django.utils import timezone


@pytest.mark.django_db
class TestSuggestionQuestionOpen:
    def test_open_when_closes_at_null(self):
        q = SuggestionQuestion.objects.create(text="q")
        assert q.is_open()
        assert q in SuggestionQuestion.objects.open()

    def test_open_when_closes_at_future(self):
        q = SuggestionQuestion.objects.create(
            text="q", closes_at=timezone.now() + timedelta(days=1)
        )
        assert q.is_open()
        assert q in SuggestionQuestion.objects.open()

    def test_closed_when_closes_at_past_or_now(self):
        now = timezone.now()
        past = SuggestionQuestion.objects.create(text="p", closes_at=now - timedelta(seconds=1))
        exact = SuggestionQuestion.objects.create(text="e", closes_at=now)
        assert not past.is_open(now)
        assert not exact.is_open(now)
        assert list(SuggestionQuestion.objects.open(now)) == []
