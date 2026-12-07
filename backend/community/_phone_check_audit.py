import logging
from typing import NamedTuple

from config.audit import AuditTarget, AuditTargetType, audit_log
from users.models import User
from users.phone import PUBLIC_FORM_PHONE_REGION, validate_phone

from community.validation import ValidationException


class PhoneCheck(NamedTuple):
    result: str
    raw_phone: str
    normalized: str | None
    user: User | None = None


def phone_details(raw_phone: str, normalized: str | None, user: User | None) -> dict:
    """Identify who typed a number without storing it: last4, plus the account it matched."""
    digits = "".join(ch for ch in (normalized or raw_phone) if ch.isdigit())
    details: dict = {"phone_last4": digits[-4:]}
    if normalized is None:
        details["invalid_phone"] = True
    if user is not None:
        # Not user_id: anyone can type a member's number, so this is a claim, not their action.
        details["matched_user_id"] = str(user.pk)
        details["membership_status"] = user.membership_status
    return details


def lookup_phone_details(raw_phone: str) -> dict:
    try:
        normalized = validate_phone(raw_phone, PUBLIC_FORM_PHONE_REGION)
    except ValidationException:
        return phone_details(raw_phone, None, None)
    user = User.objects.filter(phone_number=normalized).first()
    return phone_details(raw_phone, normalized, user)


def audit_phone_check(request, action: str, check: PhoneCheck, event_id=None) -> None:
    details = {
        "result": check.result,
        **phone_details(check.raw_phone, check.normalized, check.user),
    }
    target = (
        AuditTarget(type=AuditTargetType.EVENT, id=str(event_id), details=details)
        if event_id is not None
        else AuditTarget(details=details)
    )
    audit_log(logging.INFO, action, request, target=target)
