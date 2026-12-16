from typing import Any
from uuid import UUID

from community.cashapp.review import load_guests_and_verified
from community.events.helpers import can_edit_event
from community.validation import Code, ValidationException, raise_validation
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field
from users.permissions import PermissionKey

from mcp_gateway.cashapp_review import visible_event
from mcp_gateway.view_calls import validation_tool_error


class ManualVerification(BaseModel):
    user_id: UUID = Field(description="an attending or waitlisted guest of the event")
    reference: str = Field(
        min_length=1,
        max_length=200,
        description="where the host saw the payment, e.g. cash app screenshot, handle, date",
    )
    fund_covered: bool = Field(
        default=False,
        description="the financial barriers fund covered this guest; needs manage_users",
    )


def manual_rows(
    user: Any, event_ref: str, entries: list[ManualVerification]
) -> tuple[str, list[dict[str, Any]]]:
    try:
        event = visible_event(user, event_ref)
        if not can_edit_event(user, event):
            raise_validation(Code.Perm.DENIED, status_code=403, action="verify_guests_by_hand")
        if any(e.fund_covered for e in entries) and not user.has_permission(
            PermissionKey.MANAGE_USERS
        ):
            raise_validation(Code.Perm.DENIED, status_code=403, action="fund_covered")
        guests, verified = load_guests_and_verified(event)
    except ValidationException as exc:
        raise validation_tool_error(exc) from exc
    by_id = {g.user_id: g for g in guests}
    ids = [str(e.user_id) for e in entries]
    if len(set(ids)) != len(ids):
        raise ToolError("list each guest once")
    gone = [uid for uid in ids if uid not in by_id]
    if gone:
        raise ToolError(f"{', '.join(gone)} isn't attending or waitlisted for this event")
    return str(event.id), [
        {
            "user_id": str(e.user_id),
            "name": by_id[str(e.user_id)].display_name,
            "said_paid": by_id[str(e.user_id)].said_paid,
            "reference": e.reference,
            "already_verified": str(e.user_id) in verified,
            "fund_covered": e.fund_covered,
        }
        for e in entries
    ]
