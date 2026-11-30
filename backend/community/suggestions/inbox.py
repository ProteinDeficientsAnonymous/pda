from uuid import UUID

from config.auth import gated_jwt
from ninja import Router
from ninja.responses import Status
from users.helpers import visible_display_name

from community.models import Suggestion
from community.shared import ErrorOut
from community.suggestions.helpers import load_question, require_manage_suggestions
from community.suggestions.schemas import InboxItemOut
from community.surveys.responses import day_only
from community.validation import Code, raise_validation

router = Router()

PLAIN_BOX = "plain"


def _inbox_out(s: Suggestion, viewer) -> InboxItemOut:
    return InboxItemOut(
        id=s.id,
        body=s.body,
        question_id=s.question_id,
        question_text=s.question.text if s.question else None,
        author_name=visible_display_name(s.author, viewer) if s.author else None,
        created_at=s.created_at if s.author else day_only(s.created_at),
    )


@router.get(
    "/suggestions/admin/inbox/",
    response={200: list[InboxItemOut], 403: ErrorOut, 404: ErrorOut},
    auth=gated_jwt,
)
def list_inbox(request, question_id: str | None = None):
    require_manage_suggestions(request, "list_inbox")
    rows = Suggestion.objects.select_related("author", "question")
    if question_id == PLAIN_BOX:
        rows = rows.filter(question__isnull=True)
    elif question_id is not None:
        try:
            parsed = UUID(question_id)
        except ValueError:
            raise_validation(Code.Suggestion.QUESTION_NOT_FOUND, status_code=404)
        rows = rows.filter(question=load_question(parsed))
    ordered = list(rows)
    # Exact time would let named rows bracket an anonymous one and unmask it.
    ordered.sort(key=lambda r: str(r.id))
    ordered.sort(key=lambda r: day_only(r.created_at), reverse=True)
    return Status(200, [_inbox_out(s, request.auth) for s in ordered])
