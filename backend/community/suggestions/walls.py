from uuid import UUID

from config.audit import mark_request_anonymized
from config.auth import gated_jwt
from django.db.models import Count, Exists, OuterRef, Q
from django.utils import timezone
from ninja import Router
from ninja.responses import Status
from users.helpers import visible_display_name
from users.models import User

from community.models import IdeaWall, WallNote, WallVote
from community.shared import ErrorOut, day_only, sort_by_day_then_id
from community.suggestions.wall_access import can_manage_walls, wall_for_viewer, walls_visible_to
from community.suggestions.wall_schemas import WallDetailOut, WallNoteOut, WallSummaryOut

router = Router()

VISIBLE_NOTES = Q(notes__hidden_at__isnull=True)


def note_out(note: WallNote, viewer: User) -> WallNoteOut:
    named = note.author is not None
    return WallNoteOut(
        id=note.id,
        body=note.body,
        author_name=visible_display_name(note.author, viewer) if named else None,
        created_at=note.created_at if named else day_only(note.created_at),
        vote_count=note.vote_count,  # ty: ignore[unresolved-attribute]
        voted_by_me=note.voted_by_me,  # ty: ignore[unresolved-attribute]
        hidden=note.hidden_at is not None,
    )


def serialize_notes(wall: IdeaWall, viewer: User, can_manage: bool) -> list[WallNoteOut]:
    notes = (
        wall.notes.select_related("author")
        .annotate(
            vote_count=Count("votes"),
            voted_by_me=Exists(WallVote.objects.filter(note=OuterRef("pk"), user=viewer)),
        )
        .order_by()
    )
    if not can_manage:
        notes = notes.filter(hidden_at__isnull=True)
    # Ties go by day then id for every note, so a named neighbour can't date an anonymous one.
    ordered = sort_by_day_then_id(list(notes), lambda n: n.created_at)
    ordered.sort(key=lambda n: n.vote_count, reverse=True)
    return [note_out(n, viewer) for n in ordered]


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


@router.get(
    "/suggestions/walls/{wall_id}/",
    response={200: WallDetailOut, 404: ErrorOut},
    auth=gated_jwt,
)
def get_wall(request, wall_id: UUID):
    mark_request_anonymized(request)
    viewer = request.auth
    wall = wall_for_viewer(viewer, wall_id)
    wall = _with_note_count(IdeaWall.objects.filter(id=wall.id)).get()
    can_manage = can_manage_walls(viewer)
    people = sorted(visible_display_name(u, viewer) for u in wall.invited_users.all())
    return Status(
        200,
        WallDetailOut(
            **_summary(wall),
            invited_role_names=sorted(r.name for r in wall.invited_roles.all()),
            invited_people=people,
            can_manage=can_manage,
            notes=serialize_notes(wall, viewer, can_manage),
        ),
    )
