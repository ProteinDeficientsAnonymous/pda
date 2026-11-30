import logging

from config.audit import AuditTarget, AuditTargetType, audit_log
from config.auth import gated_jwt
from django.db.models import Count
from django.utils import timezone
from ninja import Router
from ninja.responses import Status

from community.models import SuggestionQuestion
from community.shared import ErrorOut
from community.suggestions.helpers import require_manage_suggestions
from community.suggestions.schemas import AdminQuestionOut, QuestionIn
from community.validation import Code, raise_validation

router = Router()


def admin_question_out(question: SuggestionQuestion, count: int, now) -> AdminQuestionOut:
    return AdminQuestionOut(
        id=question.id,
        text=question.text,
        closes_at=question.closes_at,
        is_open=question.is_open(now),
        created_at=question.created_at,
        suggestion_count=count,
    )


@router.get(
    "/suggestions/admin/questions/",
    response={200: list[AdminQuestionOut], 403: ErrorOut},
    auth=gated_jwt,
)
def list_questions_admin(request):
    require_manage_suggestions(request, "list_questions_admin")
    now = timezone.now()
    questions = list(SuggestionQuestion.objects.annotate(suggestion_count=Count("suggestions")))
    open_qs = sorted(
        (q for q in questions if q.is_open(now)),
        key=lambda q: (q.closes_at is None, q.closes_at or now, q.created_at),
    )
    closed = sorted(
        (q for q in questions if not q.is_open(now)), key=lambda q: q.closes_at, reverse=True
    )
    return Status(
        200, [admin_question_out(q, q.suggestion_count, now) for q in [*open_qs, *closed]]
    )


@router.post(
    "/suggestions/admin/questions/",
    response={201: AdminQuestionOut, 400: ErrorOut, 403: ErrorOut},
    auth=gated_jwt,
)
def create_question(request, payload: QuestionIn):
    require_manage_suggestions(request, "create_question")
    now = timezone.now()
    if payload.closes_at is not None and payload.closes_at <= now:
        raise_validation(Code.Suggestion.CLOSES_AT_PAST, field="closes_at", status_code=400)
    question = SuggestionQuestion.objects.create(
        text=payload.text, closes_at=payload.closes_at, created_by=request.auth
    )
    audit_log(
        logging.INFO,
        "suggestion_question_created",
        request,
        target=AuditTarget(
            type=AuditTargetType.SUGGESTION_QUESTION,
            id=str(question.id),
            details={"text": question.text},
        ),
    )
    return Status(201, admin_question_out(question, 0, now))
