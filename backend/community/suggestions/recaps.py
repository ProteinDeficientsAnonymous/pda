import logging

from config.audit import AuditTarget, AuditTargetType, audit_log
from config.auth import gated_jwt
from django.db import transaction
from ninja import Router
from ninja.responses import Status

from community.models import IdeaWall, Recap, RecapItem
from community.shared import ErrorOut
from community.suggestions.helpers import load_question, recap_out, require_manage_suggestions
from community.suggestions.schemas import RecapIn, RecapOut
from community.validation import Code, raise_validation

router = Router()


def _locked_target(payload: RecapIn) -> tuple[AuditTarget, dict]:
    """return(tuple): the audit target and the Recap lookup for the closed question or wall."""
    if payload.question_id is not None:
        question = load_question(payload.question_id, for_update=True)
        if question.is_open():
            raise_validation(Code.Suggestion.RECAP_TARGET_OPEN, status_code=400)
        target = AuditTarget(AuditTargetType.SUGGESTION_QUESTION, str(question.id))
        return target, {"question": question}
    wall = IdeaWall.objects.select_for_update().filter(id=payload.wall_id).first()
    if wall is None:
        raise_validation(Code.IdeaWall.NOT_FOUND, status_code=404)
    if wall.is_open():
        raise_validation(Code.IdeaWall.RECAP_WALL_OPEN, status_code=400)
    return AuditTarget(AuditTargetType.IDEA_WALL, str(wall.id)), {"wall": wall}


@router.put(
    "/suggestions/admin/recaps/",
    response={200: RecapOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut},
    auth=gated_jwt,
)
def upsert_recap(request, payload: RecapIn):
    require_manage_suggestions(request, "upsert_recap", str(payload.question_id or ""))
    if (payload.question_id is None) == (payload.wall_id is None):
        raise_validation(Code.Suggestion.RECAP_TARGET_REQUIRED, status_code=400)
    with transaction.atomic():
        target, lookup = _locked_target(payload)
        recap, _ = Recap.objects.get_or_create(**lookup, defaults={"posted_by": request.auth})
        recap.intro = payload.intro
        recap.save(update_fields=["intro"])
        recap.items.all().delete()
        RecapItem.objects.bulk_create(
            RecapItem(recap=recap, text=item.text, status=item.status, display_order=index)
            for index, item in enumerate(payload.items)
        )
    audit_log(
        logging.INFO,
        "suggestion_recap_saved",
        request,
        target=target._replace(details={"item_count": len(payload.items)}),
    )
    return Status(200, recap_out(recap))
