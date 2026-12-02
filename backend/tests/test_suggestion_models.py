from datetime import timedelta

import pytest
from community.models import Recap, RecapItem, RecapItemStatus, SuggestionQuestion
from django.db import IntegrityError, transaction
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


@pytest.mark.django_db
class TestRecap:
    def test_constraint_rejects_recap_without_question(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            Recap.objects.create(question=None)

    def test_items_order_by_display_order(self):
        recap = Recap.objects.create(question=SuggestionQuestion.objects.create(text="q"))
        for order, text in [(2, "c"), (0, "a"), (1, "b")]:
            RecapItem.objects.create(
                recap=recap, text=text, status=RecapItemStatus.DONE, display_order=order
            )
        assert [i.text for i in recap.items.all()] == ["a", "b", "c"]

    def test_deleting_question_cascades_to_recap_and_items(self):
        q = SuggestionQuestion.objects.create(text="q")
        recap = Recap.objects.create(question=q)
        RecapItem.objects.create(
            recap=recap, text="a", status=RecapItemStatus.TRYING, display_order=0
        )
        q.delete()
        assert not Recap.objects.exists()
        assert not RecapItem.objects.exists()
