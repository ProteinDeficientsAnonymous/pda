import json
import logging

from config.audit import AuditTarget, AuditTargetType, audit_log, mark_request_anonymized
from config.auth import GatedJWTAuth, gated_jwt
from django.db import transaction
from django.db.models import F
from ninja import Router
from ninja.responses import Status

from community.field_limits import FieldLimit
from community.models import Suggestion, SuggestionQuestion
from community.shared import ErrorOut
from community.suggestions.helpers import load_question
from community.suggestions.schemas import BoxOut, BoxQuestionOut, SuggestionIn
from community.validation import Code, raise_validation

router = Router()


def _asks_for_name(request) -> bool:
    try:
        data = json.loads(request.body)
    except ValueError:
        return False
    return isinstance(data, dict) and data.get("anonymous") is False


class BoxSubmitAuth(GatedJWTAuth):
    def authenticate(self, request, token):
        # Auth runs before payload validation, so a 422 or auth rejection still drops the actor.
        if not _asks_for_name(request):
            mark_request_anonymized(request)
        return super().authenticate(request, token)


def _box_questions() -> list[BoxQuestionOut]:
    questions = SuggestionQuestion.objects.open().order_by(
        F("closes_at").asc(nulls_last=True), "created_at"
    )
    return [BoxQuestionOut(id=q.id, text=q.text, closes_at=q.closes_at) for q in questions]


@router.get("/suggestions/box/", response={200: BoxOut}, auth=gated_jwt)
def get_box(request):
    # a refetch right after an anonymous submit would time-link it
    mark_request_anonymized(request)
    return Status(200, BoxOut(questions=_box_questions()))


@router.post(
    "/suggestions/box/",
    response={201: None, 400: ErrorOut, 404: ErrorOut},
    auth=BoxSubmitAuth(),
)
def submit_suggestion(request, payload: SuggestionIn):
    with transaction.atomic():
        body = payload.body.strip()
        if not body:
            raise_validation(Code.Suggestion.BODY_REQUIRED, status_code=400)
        if len(body) > FieldLimit.SUGGESTION_BODY:
            raise_validation(Code.Suggestion.BODY_TOO_LONG, status_code=400)
        question = None
        if payload.question_id is not None:
            question = load_question(payload.question_id, for_update=True)
            if not question.is_open():
                raise_validation(Code.Suggestion.QUESTION_CLOSED, status_code=400)
        Suggestion.objects.create(
            body=body,
            question=question,
            author=None if payload.anonymous else request.auth,
        )
        # Target is the question, never the suggestion row, so the trail can't point at it.
        audit_log(
            logging.INFO,
            "suggestion_submitted",
            request,
            target=AuditTarget(
                type=AuditTargetType.SUGGESTION_QUESTION,
                id=str(question.id) if question else "",
            ),
        )
    return Status(201, None)
