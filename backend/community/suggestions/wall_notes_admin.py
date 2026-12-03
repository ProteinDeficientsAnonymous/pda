from uuid import UUID

from config.auth import gated_jwt
from django.db import transaction
from django.utils import timezone
from ninja import Router
from ninja.responses import Status

from community.models import WallNote
from community.shared import ErrorOut
from community.suggestions.walls_admin import audit_wall, require_manage_walls
from community.validation import Code, raise_validation

router = Router()


def _note_details(note: WallNote) -> dict | None:
    # An anonymous note's id leads to its exact post time, which could be matched to its author.
    return {"note_id": str(note.id)} if note.author_id else None


def _locked_note(note_id: UUID) -> WallNote:
    note = WallNote.objects.select_for_update().select_related("wall").filter(id=note_id).first()
    if note is None:
        raise_validation(Code.IdeaWall.NOTE_NOT_FOUND, status_code=404)
    return note


@router.post(
    "/suggestions/admin/walls/notes/{note_id}/hide/",
    response={204: None, 403: ErrorOut, 404: ErrorOut},
    auth=gated_jwt,
)
def hide_note(request, note_id: UUID):
    require_manage_walls(request, "hide_wall_note")
    with transaction.atomic():
        note = _locked_note(note_id)
        if note.hidden_at is not None:
            return Status(204, None)
        note.hidden_at = timezone.now()
        note.hidden_by = request.auth
        note.save(update_fields=["hidden_at", "hidden_by"])
    audit_wall(request, "wall_note_hidden", note.wall, _note_details(note))
    return Status(204, None)


@router.post(
    "/suggestions/admin/walls/notes/{note_id}/unhide/",
    response={204: None, 403: ErrorOut, 404: ErrorOut},
    auth=gated_jwt,
)
def unhide_note(request, note_id: UUID):
    require_manage_walls(request, "unhide_wall_note")
    with transaction.atomic():
        note = _locked_note(note_id)
        if note.hidden_at is None:
            return Status(204, None)
        note.hidden_at = None
        note.hidden_by = None
        note.save(update_fields=["hidden_at", "hidden_by"])
    audit_wall(request, "wall_note_unhidden", note.wall, _note_details(note))
    return Status(204, None)
