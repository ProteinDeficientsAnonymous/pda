from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from community.field_limits import FieldLimit


class QuestionIn(BaseModel):
    text: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=FieldLimit.SHORT_TEXT),
    ]
    closes_at: datetime | None = None


class QuestionPatchIn(BaseModel):
    text: (
        Annotated[
            str,
            StringConstraints(
                strip_whitespace=True, min_length=1, max_length=FieldLimit.SHORT_TEXT
            ),
        ]
        | None
    ) = None
    closes_at: datetime | None = None


class AdminQuestionOut(BaseModel):
    id: UUID
    text: str
    closes_at: datetime | None
    is_open: bool
    created_at: datetime
    suggestion_count: int
