import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from django.db import models
from django.db.models import Q
from django.utils import timezone

from community.field_limits import FieldLimit

if TYPE_CHECKING:
    from django.db.models import Manager


class SuggestionQuestionQuerySet(models.QuerySet["SuggestionQuestion"]):
    def open(self, now: datetime | None = None):
        now = now or timezone.now()
        return self.filter(Q(closes_at__isnull=True) | Q(closes_at__gt=now))


class SuggestionQuestion(models.Model):
    if TYPE_CHECKING:
        created_by_id: uuid.UUID | None
        suggestions: "Manager[Suggestion]"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    text = models.CharField(max_length=FieldLimit.SHORT_TEXT)
    closes_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        "users.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    objects = SuggestionQuestionQuerySet.as_manager()

    class Meta:
        app_label = "community"
        ordering = ["-created_at"]

    def __str__(self):
        return self.text

    def is_open(self, now: datetime | None = None) -> bool:
        now = now or timezone.now()
        return self.closes_at is None or self.closes_at > now


class Suggestion(models.Model):
    if TYPE_CHECKING:
        question_id: uuid.UUID | None
        author_id: uuid.UUID | None

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    body = models.TextField(max_length=FieldLimit.SUGGESTION_BODY)
    question = models.ForeignKey(
        SuggestionQuestion,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="suggestions",
    )
    author = models.ForeignKey(
        "users.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "community"
        ordering = ["-created_at"]
