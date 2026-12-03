from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    Field,
    StrictBool,
    StringConstraints,
    model_validator,
)

from community.field_limits import FieldLimit
from community.models.choices import RecapItemStatus


class QuestionIn(BaseModel):
    text: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=FieldLimit.SHORT_TEXT),
    ]
    closes_at: AwareDatetime | None = None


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
    closes_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def _check_patch(self):
        if not self.model_fields_set:
            raise ValueError("at least one field is required")
        if "text" in self.model_fields_set and self.text is None:
            raise ValueError("text cannot be null")
        return self


class RecapItemOut(BaseModel):
    text: str
    status: RecapItemStatus


class RecapOut(BaseModel):
    question_id: UUID | None
    question_text: str | None
    wall_id: UUID | None
    intro: str
    items: list[RecapItemOut]
    posted_at: datetime


class AdminQuestionOut(BaseModel):
    id: UUID
    text: str
    closes_at: datetime | None
    is_open: bool
    created_at: datetime
    suggestion_count: int
    recap: RecapOut | None = None


class BoxQuestionOut(BaseModel):
    id: UUID
    text: str
    closes_at: datetime | None


class BoxOut(BaseModel):
    questions: list[BoxQuestionOut]
    recaps: list[RecapOut]


class SuggestionIn(BaseModel):
    body: str
    question_id: UUID | None = None
    anonymous: StrictBool = True


class InboxItemOut(BaseModel):
    id: UUID
    body: str
    question_id: UUID | None
    question_text: str | None
    author_name: str | None
    created_at: datetime


class RecapItemIn(BaseModel):
    text: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=FieldLimit.SHORT_TEXT),
    ]
    status: RecapItemStatus


class RecapIn(BaseModel):
    question_id: UUID | None = None
    wall_id: UUID | None = None
    intro: str = Field("", max_length=FieldLimit.SUGGESTION_RECAP_INTRO)
    items: list[RecapItemIn] = Field(min_length=1, max_length=50)
