from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AdminQuestionOut(BaseModel):
    id: UUID
    text: str
    closes_at: datetime | None
    is_open: bool
    created_at: datetime
    suggestion_count: int
