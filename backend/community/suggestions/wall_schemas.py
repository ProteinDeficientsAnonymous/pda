from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class WallSummaryOut(BaseModel):
    id: UUID
    prompt: str
    closes_at: datetime | None
    is_open: bool
    note_count: int
