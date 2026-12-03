import json
import logging
from uuid import UUID

from config.audit import AuditTarget, AuditTargetType, audit_log, mark_request_anonymized
from config.auth import GatedJWTAuth, gated_jwt
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.utils import timezone
from ninja import Router
from ninja.responses import Status
from users.helpers import visible_display_name
from users.models import User

from community.field_limits import FieldLimit
from community.models import IdeaWall, Recap, WallNote, WallVote
from community.shared import ErrorOut, day_only, sort_by_day_then_id
from community.suggestions.helpers import recap_out
from community.suggestions.wall_access import (
    can_manage_walls,
    note_for_viewer,
    wall_for_viewer,
    walls_visible_to,
)
from community.suggestions.wall_schemas import (
    WallDetailOut,
    WallNoteIn,
    WallNoteOut,
    WallSummaryOut,
    WallVoteOut,
)
from community.validation import Code, raise_validation

router = Router()


def _asks_anonymous(request) -> bool:
    try:
        data = json.loads(request.body)
    except ValueError:
        return False
    # Anything but an absent or explicit false flag errs toward anonymous.
    return isinstance(data, dict) and data.get("anonymous", False) is not False


class WallNoteAuth(GatedJWTAuth):
    def authenticate(self, request, token):
        # Auth runs before payload validation, so a 422 or auth rejection still drops the actor.
        if _asks_anonymous(request):
            mark_request_anonymized(request)
        return super().authenticate(request, token)


class VoteAuth(GatedJWTAuth):
    def authenticate(self, request, token):
        # Request logs would otherwise show who +1'd which note.
        mark_request_anonymized(request)
        return super().authenticate(request, token)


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


def _closed_wall_recap(wall: IdeaWall):
    # A reopened wall keeps its recap but only shows it once it closes again.
    if wall.is_open():
        return None
    recap = Recap.objects.filter(wall=wall).prefetch_related("items").first()
    return recap_out(recap) if recap else None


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
            recap=_closed_wall_recap(wall),
            notes=serialize_notes(wall, viewer, can_manage),
        ),
    )


@router.post(
    "/suggestions/walls/{wall_id}/notes/",
    response={201: WallNoteOut, 400: ErrorOut, 404: ErrorOut},
    auth=WallNoteAuth(),
)
def post_note(request, wall_id: UUID, payload: WallNoteIn):
    with transaction.atomic():
        wall = wall_for_viewer(request.auth, wall_id)
        # Lock so a concurrent close can't slip a note onto a closed wall.
        wall = IdeaWall.objects.select_for_update().get(id=wall.id)
        if not wall.is_open():
            raise_validation(Code.IdeaWall.CLOSED, status_code=400)
        body = payload.body.strip()
        if not body:
            raise_validation(Code.IdeaWall.NOTE_BODY_REQUIRED, status_code=400)
        if len(body) > FieldLimit.WALL_NOTE_BODY:
            raise_validation(Code.IdeaWall.NOTE_BODY_TOO_LONG, status_code=400)
        note = WallNote.objects.create(
            wall=wall, body=body, author=None if payload.anonymous else request.auth
        )
        # Target is the wall, never the note, so the trail can't point at an anonymous row.
        audit_log(
            logging.INFO,
            "wall_note_posted",
            request,
            target=AuditTarget(type=AuditTargetType.IDEA_WALL, id=str(wall.id)),
        )
    note.vote_count = 0  # ty: ignore[unresolved-attribute]
    note.voted_by_me = False  # ty: ignore[unresolved-attribute]
    return Status(201, note_out(note, request.auth))


def _votable_note(request, note_id: UUID) -> WallNote:
    note = note_for_viewer(request.auth, note_id)
    if not note.wall.is_open():
        raise_validation(Code.IdeaWall.CLOSED, status_code=400)
    return note


def _vote_out(note: WallNote, user: User) -> WallVoteOut:
    votes = WallVote.objects.filter(note=note)
    return WallVoteOut(vote_count=votes.count(), voted_by_me=votes.filter(user=user).exists())


VOTE_URL = "/suggestions/walls/notes/{note_id}/vote/"
VOTE_RESPONSES = {200: WallVoteOut, 400: ErrorOut, 404: ErrorOut}


@router.post(VOTE_URL, response=VOTE_RESPONSES, auth=VoteAuth())
def add_vote(request, note_id: UUID):
    note = _votable_note(request, note_id)
    WallVote.objects.get_or_create(note=note, user=request.auth)
    return Status(200, _vote_out(note, request.auth))


@router.delete(VOTE_URL, response=VOTE_RESPONSES, auth=VoteAuth())
def remove_vote(request, note_id: UUID):
    note = _votable_note(request, note_id)
    WallVote.objects.filter(note=note, user=request.auth).delete()
    return Status(200, _vote_out(note, request.auth))
