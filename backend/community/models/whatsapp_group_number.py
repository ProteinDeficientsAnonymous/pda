import uuid

from django.db import models
from django.utils import timezone


class WhatsAppGroupNumber(models.Model):
    """WhatsApp-group number with no site account; deleted when its join request is approved."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone_number = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=150, blank=True, default="")
    added_at = models.DateTimeField(default=timezone.now)

    class Meta:
        app_label = "community"
        ordering = ["added_at"]

    def __str__(self) -> str:
        return f"WhatsAppGroupNumber({self.id})"
