import logging
from uuid import UUID

from config.audit import AuditTarget, AuditTargetType, audit_log
from users.permissions import PermissionKey

from community.models import Recap, SuggestionQuestion
from community.suggestions.schemas import RecapItemOut, RecapOut
from community.validation import Code, raise_validation


def require_manage_suggestions(request, endpoint: str, target_id: str = "") -> None:
    """Raise 403 and write a permission_denied audit unless the caller has MANAGE_SUGGESTIONS.

    request(HttpRequest): the authenticated request.
    endpoint(str): operation name recorded in the audit entry.
    target_id(str): id of the question being acted on, if any.
    """
    if request.auth.has_permission(PermissionKey.MANAGE_SUGGESTIONS):
        return
    audit_log(
        logging.WARNING,
        "permission_denied",
        request,
        persist=False,
        target=AuditTarget(
            type=AuditTargetType.SUGGESTION_QUESTION,
            id=target_id,
            details={
                "endpoint": endpoint,
                "required_permission": PermissionKey.MANAGE_SUGGESTIONS,
            },
        ),
    )
    raise_validation(Code.Perm.DENIED, status_code=403, action="manage_suggestions")


def load_question(question_id: UUID, *, for_update: bool = False) -> SuggestionQuestion:
    """return(SuggestionQuestion): the question; row-locked when for_update (inside atomic)."""
    qs = (
        SuggestionQuestion.objects.select_for_update() if for_update else SuggestionQuestion.objects
    )
    try:
        return qs.get(id=question_id)
    except SuggestionQuestion.DoesNotExist:
        raise_validation(Code.Suggestion.QUESTION_NOT_FOUND, status_code=404)


def recap_out(recap: Recap) -> RecapOut:
    return RecapOut(
        question_id=recap.question_id,
        question_text=recap.question.text,
        intro=recap.intro,
        items=[RecapItemOut(text=i.text, status=i.status) for i in recap.items.all()],
        posted_at=recap.posted_at,
    )
