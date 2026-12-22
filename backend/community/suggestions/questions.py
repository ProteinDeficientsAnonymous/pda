import logging
from uuid import UUID

from config.audit import AuditTarget, AuditTargetType, audit_log
from config.auth import gated_jwt
from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from ninja import Router
from ninja.responses import Status

from community.models import SuggestionQuestion
from community.shared import ErrorOut
from community.suggestions.helpers import load_question, recap_out, require_manage_suggestions
from community.suggestions.schemas import AdminQuestionOut, QuestionIn, QuestionPatchIn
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
        recap=recap_out(recap) if (recap := getattr(question, "recap", None)) else None,
    )


@router.get(
    "/suggestions/admin/questions/",
    response={200: list[AdminQuestionOut], 403: ErrorOut},
    auth=gated_jwt,
)
def list_questions_admin(request):
    require_manage_suggestions(request, "list_questions_admin")
    now = timezone.now()
    questions = list(
        SuggestionQuestion.objects.annotate(suggestion_count=Count("suggestions"))
        .select_related("recap")
        .prefetch_related("recap__items")
    )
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


@router.patch(
    "/suggestions/admin/questions/{question_id}/",
    response={200: AdminQuestionOut, 403: ErrorOut, 404: ErrorOut},
    auth=gated_jwt,
)
def update_question(request, question_id: UUID, payload: QuestionPatchIn):
    require_manage_suggestions(request, "update_question", str(question_id))
    changes = payload.model_dump(exclude_unset=True)
    with transaction.atomic():
        question = load_question(question_id, for_update=True)
        for field, value in changes.items():
            setattr(question, field, value)
        question.save(update_fields=list(changes))
    audit_log(
        logging.INFO,
        "suggestion_question_updated",
        request,
        target=AuditTarget(
            type=AuditTargetType.SUGGESTION_QUESTION,
            id=str(question.id),
            details={"fields": sorted(changes)},
        ),
    )
    return Status(200, admin_question_out(question, question.suggestions.count(), timezone.now()))


@router.post(
    "/suggestions/admin/questions/{question_id}/close/",
    response={200: AdminQuestionOut, 403: ErrorOut, 404: ErrorOut},
    auth=gated_jwt,
)
def close_question(request, question_id: UUID):
    require_manage_suggestions(request, "close_question", str(question_id))
    now = timezone.now()
    with transaction.atomic():
        question = load_question(question_id, for_update=True)
        was_open = question.is_open(now)
        if was_open:
            question.closes_at = now
            question.save(update_fields=["closes_at"])
    if was_open:
        audit_log(
            logging.INFO,
            "suggestion_question_closed",
            request,
            target=AuditTarget(type=AuditTargetType.SUGGESTION_QUESTION, id=str(question.id)),
        )
    return Status(200, admin_question_out(question, question.suggestions.count(), now))
