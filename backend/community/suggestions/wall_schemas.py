from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, StrictBool


class WallSummaryOut(BaseModel):
    id: UUID
    prompt: str
    closes_at: datetime | None
    is_open: bool
    note_count: int


class WallNoteOut(BaseModel):
    id: UUID
    body: str
    author_name: str | None
    created_at: datetime
    vote_count: int
    voted_by_me: bool
    hidden: bool


class WallDetailOut(WallSummaryOut):
    invited_role_names: list[str]
    invited_people: list[str]
    can_manage: bool
    notes: list[WallNoteOut]


class WallNoteIn(BaseModel):
    body: str
    anonymous: StrictBool = False


class WallVoteOut(BaseModel):
    vote_count: int
    voted_by_me: bool
