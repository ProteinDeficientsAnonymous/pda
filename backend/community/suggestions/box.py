from config.auth import gated_jwt
from django.db.models import F
from ninja import Router
from ninja.responses import Status

from community.models import SuggestionQuestion
from community.suggestions.schemas import BoxOut, BoxQuestionOut

router = Router()


def _box_questions() -> list[BoxQuestionOut]:
    questions = SuggestionQuestion.objects.open().order_by(
        F("closes_at").asc(nulls_last=True), "created_at"
    )
    return [BoxQuestionOut(id=q.id, text=q.text, closes_at=q.closes_at) for q in questions]


@router.get("/suggestions/box/", response={200: BoxOut}, auth=gated_jwt)
def get_box(request):
    return Status(200, BoxOut(questions=_box_questions()))
