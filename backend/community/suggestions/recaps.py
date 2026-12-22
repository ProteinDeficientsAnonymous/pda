import logging

from config.audit import AuditTarget, AuditTargetType, audit_log
from config.auth import gated_jwt
from django.db import transaction
from ninja import Router
from ninja.responses import Status

from community.models import Recap, RecapItem
from community.shared import ErrorOut
from community.suggestions.helpers import load_question, recap_out, require_manage_suggestions
from community.suggestions.schemas import RecapIn, RecapOut
from community.validation import Code, raise_validation

router = Router()


@router.put(
    "/suggestions/admin/recaps/",
    response={200: RecapOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut},
    auth=gated_jwt,
)
def upsert_recap(request, payload: RecapIn):
    require_manage_suggestions(request, "upsert_recap", str(payload.question_id))
    with transaction.atomic():
        question = load_question(payload.question_id, for_update=True)
        if question.is_open():
            raise_validation(Code.Suggestion.RECAP_TARGET_OPEN, status_code=400)
        recap, _ = Recap.objects.get_or_create(
            question=question, defaults={"posted_by": request.auth}
        )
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
        target=AuditTarget(
            type=AuditTargetType.SUGGESTION_QUESTION,
            id=str(question.id),
            details={"item_count": len(payload.items)},
        ),
    )
    return Status(200, recap_out(recap))
