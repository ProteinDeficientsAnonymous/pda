from typing import Annotated, Any
from uuid import UUID

from asgiref.sync import sync_to_async
from community.cashapp.review import load_guests_and_verified
from community.events.helpers import can_edit_event
from community.events.schemas import BulkPaymentVerifyIn
from community.rsvps.host import verify_guest_payments as verify_guest_payments_view
from community.validation import Code, ValidationException, raise_validation
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field
from users.permissions import PermissionKey

from mcp_gateway.cashapp_review import visible_event
from mcp_gateway.confirm import Confirmed, ConfirmToken, issue_confirm_token, use_confirm_token
from mcp_gateway.server import current_user, pda_tool
from mcp_gateway.tools.events_write import EventRef
from mcp_gateway.view_calls import call_view, validation_tool_error


class ManualVerification(BaseModel):
    user_id: UUID = Field(description="an attending or waitlisted guest of the event")
    reference: str = Field(
        min_length=1,
        max_length=200,
        description="where the host saw the payment, e.g. cash app screenshot, handle, date",
    )


def _guests_to_verify(user: Any, event_ref: str, entries: list[ManualVerification]):
    try:
        event = visible_event(user, event_ref)
        if not can_edit_event(user, event):
            raise_validation(Code.Perm.DENIED, status_code=403, action="verify_guests_by_hand")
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
        }
        for e in entries
    ]


@pda_tool(
    PermissionKey.IMPORT_PAYMENTS,
    description=(
        "mark guests' payments host-verified when the host has seen the payment but it isn't in a "
        "cash app csv (e.g. it came through under another name, or after the export). send the "
        "event and each guest's user_id with a short reference saying where the payment was "
        "seen. only for guests the user named and confirmed. the first call saves nothing and "
        "returns to_verify and a confirm_token: show that list, get an explicit yes, then call "
        "again with the same arguments and the token. prefer review_cashapp_payments when the "
        "payment is in the csv."
    ),
)
async def verify_guests_by_hand(
    event: EventRef,
    guests: Annotated[list[ManualVerification], Field(min_length=1, max_length=50)],
    confirm_token: ConfirmToken = None,
) -> dict[str, Any]:
    user = await current_user()
    event_id, rows = await sync_to_async(_guests_to_verify)(user, event, guests)
    pending = [r for r in rows if not r["already_verified"]]
    if not pending:
        raise ToolError("everyone listed is already verified; nothing to do")
    bound = Confirmed(
        user.pk,
        target_id=event_id,
        action="verify_by_hand",
        changes=[(r["user_id"], r["reference"]) for r in pending],
        state=sorted(r["user_id"] for r in rows if r["already_verified"]),
    )
    if confirm_token is None:
        return {
            "event_id": event_id,
            "to_verify": pending,
            "already_verified": [r for r in rows if r["already_verified"]],
            "confirm_token": issue_confirm_token(bound),
        }
    await use_confirm_token(confirm_token, bound)
    payload = BulkPaymentVerifyIn(user_ids=[UUID(r["user_id"]) for r in pending])
    result = await call_view(
        verify_guest_payments_view, user, event_id=UUID(event_id), payload=payload
    )
    return {"event_id": event_id, **result}
