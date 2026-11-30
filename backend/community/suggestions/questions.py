from config.auth import gated_jwt
from django.db.models import Count
from django.utils import timezone
from ninja import Router
from ninja.responses import Status

from community.models import SuggestionQuestion
from community.shared import ErrorOut
from community.suggestions.helpers import require_manage_suggestions
from community.suggestions.schemas import AdminQuestionOut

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
