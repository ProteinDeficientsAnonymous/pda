import logging
from typing import NamedTuple

from config.audit import AuditTarget, AuditTargetType, audit_log
from users.models import User


class PhoneCheck(NamedTuple):
    result: str
    raw_phone: str
    normalized: str | None
    user: User | None = None


def audit_phone_check(request, action: str, check: PhoneCheck, event_id=None) -> None:
    """Record which branch a phone lookup took; last4 lets an admin match a typo'd number."""
    digits = "".join(ch for ch in (check.normalized or check.raw_phone) if ch.isdigit())
    details: dict = {"result": check.result, "phone_last4": digits[-4:]}
    if check.normalized is None:
        details["invalid_phone"] = True
    if check.user is not None:
        details["user_id"] = str(check.user.pk)
        details["membership_status"] = check.user.membership_status
    target = (
        AuditTarget(type=AuditTargetType.EVENT, id=str(event_id), details=details)
        if event_id is not None
        else AuditTarget(details=details)
    )
    audit_log(logging.INFO, action, request, target=target)
