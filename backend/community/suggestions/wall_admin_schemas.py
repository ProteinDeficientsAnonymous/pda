from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, StringConstraints, model_validator

from community.field_limits import FieldLimit
from community.suggestions.schemas import RecapOut

Prompt = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=FieldLimit.SHORT_TEXT)
]


class WallIn(BaseModel):
    prompt: Prompt
    closes_at: AwareDatetime | None = None


class WallPatchIn(BaseModel):
    prompt: Prompt | None = None
    closes_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def _check_patch(self):
        if not self.model_fields_set:
            raise ValueError("at least one field is required")
        if "prompt" in self.model_fields_set and self.prompt is None:
            raise ValueError("prompt cannot be null")
        return self


class WallInvitesIn(BaseModel):
    user_ids: list[UUID]
    role_ids: list[UUID]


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
    recap: RecapOut | None
