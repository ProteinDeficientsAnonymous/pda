from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, StringConstraints

from community.field_limits import FieldLimit

Prompt = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=FieldLimit.SHORT_TEXT)
]


class WallIn(BaseModel):
    prompt: Prompt
    closes_at: AwareDatetime | None = None


class WallInviteeOut(BaseModel):
    id: UUID
    full_name: str
    phone_number: str


class WallAdminOut(BaseModel):
    id: UUID
    prompt: str
    closes_at: datetime | None
    is_open: bool
    note_count: int
    hidden_count: int
    invited_users: list[WallInviteeOut]
    invited_role_ids: list[UUID]
