import uuid

from django.db import models
from django.utils import timezone


class WhatsAppGroupNumber(models.Model):
    """A phone number in the community WhatsApp group that has no site account.

    Removed when the number's join request is approved (the user's own
    has_joined_whatsapp flag takes over from then on).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone_number = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=150, blank=True, default="")
    added_at = models.DateTimeField(default=timezone.now)

    class Meta:
        app_label = "community"
        ordering = ["added_at"]

    def __str__(self) -> str:
        return f"WhatsAppGroupNumber({self.id})"
