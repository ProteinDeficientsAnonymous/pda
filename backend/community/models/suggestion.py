import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from django.db import models
from django.db.models import Q
from django.utils import timezone

from community.field_limits import FieldLimit
from community.models.choices import RecapItemStatus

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


class IdeaWallQuerySet(models.QuerySet["IdeaWall"]):
    def open(self, now: datetime | None = None):
        now = now or timezone.now()
        return self.filter(Q(closes_at__isnull=True) | Q(closes_at__gt=now))


class IdeaWall(models.Model):
    if TYPE_CHECKING:
        created_by_id: uuid.UUID | None
        notes: "Manager[WallNote]"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    prompt = models.CharField(max_length=FieldLimit.SHORT_TEXT)
    closes_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        "users.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    invited_users = models.ManyToManyField("users.User", blank=True, related_name="idea_walls")
    invited_roles = models.ManyToManyField("users.Role", blank=True, related_name="idea_walls")

    objects = IdeaWallQuerySet.as_manager()

    class Meta:
        app_label = "community"
        ordering = ["-created_at"]

    def __str__(self):
        return self.prompt

    def is_open(self, now: datetime | None = None) -> bool:
        now = now or timezone.now()
        return self.closes_at is None or self.closes_at > now


class WallNote(models.Model):
    if TYPE_CHECKING:
        wall_id: uuid.UUID
        author_id: uuid.UUID | None
        hidden_by_id: uuid.UUID | None
        votes: "Manager[WallVote]"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    wall = models.ForeignKey(IdeaWall, on_delete=models.CASCADE, related_name="notes")
    body = models.CharField(max_length=FieldLimit.WALL_NOTE_BODY)
    author = models.ForeignKey(
        "users.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    hidden_at = models.DateTimeField(null=True, blank=True)
    hidden_by = models.ForeignKey(
        "users.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "community"


class WallVote(models.Model):
    # No timestamp: a vote time could be lined up against an anonymous note.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    note = models.ForeignKey(WallNote, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey("users.User", on_delete=models.CASCADE, related_name="+")

    class Meta:
        app_label = "community"
        constraints = [models.UniqueConstraint(fields=["note", "user"], name="unique_wall_vote")]


class Recap(models.Model):
    if TYPE_CHECKING:
        question_id: uuid.UUID | None
        wall_id: uuid.UUID | None
        posted_by_id: uuid.UUID | None
        items: "Manager[RecapItem]"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    question = models.OneToOneField(
        SuggestionQuestion,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="recap",
    )
    wall = models.OneToOneField(
        IdeaWall,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="recap",
    )
    intro = models.TextField(max_length=FieldLimit.SUGGESTION_RECAP_INTRO, blank=True, default="")
    posted_by = models.ForeignKey(
        "users.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    posted_at = models.DateTimeField(default=timezone.now)

    class Meta:
        app_label = "community"
        constraints = [
            models.CheckConstraint(
                condition=Q(question__isnull=False, wall__isnull=True)
                | Q(question__isnull=True, wall__isnull=False),
                name="recap_exactly_one_target",
            )
        ]


class RecapItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recap = models.ForeignKey(Recap, on_delete=models.CASCADE, related_name="items")
    text = models.CharField(max_length=FieldLimit.SHORT_TEXT)
    status = models.CharField(max_length=20, choices=RecapItemStatus.choices)
    display_order = models.PositiveIntegerField()

    class Meta:
        app_label = "community"
        ordering = ["display_order"]
