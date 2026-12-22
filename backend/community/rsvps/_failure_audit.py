import logging
from functools import wraps

from config.audit import AuditTarget, AuditTargetType, audit_log_before_raise

from community._phone_check_audit import lookup_phone_details
from community.validation import ValidationException


def audit_rsvp_failure(view_func):
    """Audit an rsvp the member couldn't save (full, closed, bad answers, …) as rsvp_failed."""

    @wraps(view_func)
    def wrapper(request, event_id, *args, **kwargs):
        try:
            return view_func(request, event_id, *args, **kwargs)
        except ValidationException as exc:
            details = {"code": exc.code, **_who(request, kwargs.get("payload"))}
            audit_log_before_raise(
                logging.WARNING,
                "rsvp_failed",
                request,
                target=AuditTarget(type=AuditTargetType.EVENT, id=str(event_id), details=details),
            )
            raise

    return wrapper


def _who(request, payload) -> dict:
    user_pk = getattr(getattr(request, "auth", None), "pk", None)
    if user_pk:
        return {"user_id": str(user_pk)}
    phone = getattr(payload, "phone_number", None)
    return lookup_phone_details(phone) if phone else {}
