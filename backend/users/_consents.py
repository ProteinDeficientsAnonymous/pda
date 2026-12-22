"""Consent type registry mapping each consent to its User timestamp field."""

from datetime import UTC, datetime

from django.db import models
from django.utils import timezone


class ConsentType(models.TextChoices):
    GUIDELINES = "guidelines", "Community guidelines"
    SMS = "sms", "SMS policy"
    CONTACT_PRIVACY = "contact_privacy", "Contact privacy"
    ATTENDANCE_POLICY = "attendance_policy", "Attendance policy"


CONSENT_FIELDS: dict[ConsentType, str] = {
    ConsentType.GUIDELINES: "guidelines_consent_at",
    ConsentType.SMS: "sms_consent_at",
    ConsentType.CONTACT_PRIVACY: "contact_privacy_consent_at",
    ConsentType.ATTENDANCE_POLICY: "attendance_policy_consent_at",
}

# Consent given before this moment was for an older sms policy. Bump when the policy changes materially.
SMS_POLICY_UPDATED_AT = datetime(2026, 12, 17, 1, 35, tzinfo=UTC)


def sms_consent_is_current(consent_at: datetime | None) -> bool:
    return consent_at is not None and consent_at >= SMS_POLICY_UPDATED_AT


def stamp_consents(user, consent_types) -> list[str]:
    """Stamp the given consent types, never overwriting existing ones; returns changed field names."""
    now = timezone.now()
    changed: list[str] = []
    for consent_type in consent_types:
        field = CONSENT_FIELDS[ConsentType(consent_type)]
        existing = getattr(user, field)
        stale_sms = consent_type == ConsentType.SMS and not sms_consent_is_current(existing)
        if existing is None or stale_sms:
            setattr(user, field, now)
            changed.append(field)
    return changed
