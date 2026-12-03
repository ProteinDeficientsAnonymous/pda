from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from users.models import User

from notifications.models import Notification, NotificationType
from notifications.service import notify_users

if TYPE_CHECKING:
    from community.models import IdeaWall

MESSAGE_LIMIT = Notification._meta.get_field("message").max_length


def _invite_message(wall: IdeaWall) -> str:
    message = f"you've been added to an idea wall: {wall.prompt}"
    if len(message) <= MESSAGE_LIMIT:
        return message
    return message[: MESSAGE_LIMIT - 1] + "…"


def notify_wall_invitees(wall: IdeaWall, user_ids: set[UUID], actor: User) -> None:
    """Tell people newly added to a wall; nobody hears twice about the same wall."""
    already = Notification.objects.filter(
        idea_wall=wall, notification_type=NotificationType.WALL_INVITE
    ).values_list("recipient_id", flat=True)
    recipient_ids = [str(pk) for pk in user_ids - set(already) - {actor.pk}]
    if not recipient_ids:
        return
    message = _invite_message(wall)
    Notification.objects.bulk_create(
        [
            Notification(
                recipient_id=rid,
                notification_type=NotificationType.WALL_INVITE,
                idea_wall=wall,
                message=message,
            )
            for rid in recipient_ids
        ]
    )
    notify_users(recipient_ids)
