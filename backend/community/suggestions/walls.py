from config.audit import mark_request_anonymized
from config.auth import gated_jwt
from django.db.models import Count, Q
from django.utils import timezone
from ninja import Router
from ninja.responses import Status

from community.models import IdeaWall
from community.suggestions.wall_access import walls_visible_to
from community.suggestions.wall_schemas import WallSummaryOut

router = Router()

VISIBLE_NOTES = Q(notes__hidden_at__isnull=True)


def _summary(wall: IdeaWall) -> dict:
    return {
        "id": wall.id,
        "prompt": wall.prompt,
        "closes_at": wall.closes_at,
        "is_open": wall.is_open(),
        "note_count": wall.note_count,  # ty: ignore[unresolved-attribute]
    }


def _with_note_count(walls):
    return walls.annotate(note_count=Count("notes", filter=VISIBLE_NOTES, distinct=True))


@router.get("/suggestions/walls/", response={200: list[WallSummaryOut]}, auth=gated_jwt)
def list_walls(request):
    # a refetch right after an anonymous post would time-link it
    mark_request_anonymized(request)
    walls = list(_with_note_count(walls_visible_to(request.auth)).order_by("-created_at"))
    now = timezone.now()
    walls.sort(key=lambda w: not w.is_open(now))
    return Status(200, [WallSummaryOut(**_summary(w)) for w in walls])
