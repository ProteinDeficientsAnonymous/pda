from datetime import datetime

from pydantic import BaseModel


class NotificationOut(BaseModel):
    id: str
    notification_type: str
    event_id: str | None
    survey_id: str | None
    idea_wall_id: str | None
    related_user_id: str | None
    message: str
    is_read: bool
    created_at: datetime


class UnreadCountOut(BaseModel):
    count: int


class SseTicketOut(BaseModel):
    ticket: str
