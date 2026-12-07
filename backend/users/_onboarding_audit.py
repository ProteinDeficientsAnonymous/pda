import logging
from functools import wraps

from community.validation import ValidationException
from config.audit import AuditTarget, AuditTargetType, audit_log_before_raise


def audit_onboarding_failure(view_func):
    """Audit a rejected onboarding/new-password submit as onboarding_failed."""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        try:
            return view_func(request, *args, **kwargs)
        except ValidationException as exc:
            audit_log_before_raise(
                logging.WARNING,
                "onboarding_failed",
                request,
                target=AuditTarget(
                    type=AuditTargetType.USER,
                    id=str(request.auth.pk),
                    details={"code": exc.code, "field": exc.field},
                ),
            )
            raise

    return wrapper
