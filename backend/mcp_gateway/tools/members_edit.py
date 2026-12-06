from typing import Annotated, Any
from uuid import UUID

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from users.api import update_user
from users.models import User
from users.permissions import PermissionKey
from users.schemas import UserPatchIn

from mcp_gateway.confirm import Confirmed, ConfirmToken, issue_confirm_token, use_confirm_token
from mcp_gateway.server import current_user, pda_tool
from mcp_gateway.view_calls import call_view

NewValue = Annotated[str | None, Field(min_length=1)]


class ContactChanges(BaseModel):
    """New values; omit a field to keep it."""

    model_config = ConfigDict(extra="forbid")

    first_name: NewValue = None
    last_name: NewValue = None
    email: NewValue = None
    phone_number: NewValue = None


@pda_tool(
    PermissionKey.MANAGE_USERS,
    description=(
        "fix the name, email or phone number of a member or a tentative person. a tentative "
        "person's open join request is updated to match. nothing is emailed or texted. the first "
        "call changes nothing and returns the member, each change and a confirm_token: show "
        "that, get an explicit yes, then call again with the same arguments and the token."
    ),
)
async def update_member(
    member_id: Annotated[UUID, Field(description="the member's id, from find_members")],
    changes: ContactChanges,
    confirm_token: ConfirmToken = None,
) -> dict[str, Any]:
    user = await current_user()
    try:
        member = await User.objects.managed_or_archived().aget(pk=member_id)
    except User.DoesNotExist:
        raise ToolError(f"no member with id {member_id}") from None
    new = changes.model_dump(exclude_none=True)
    if not new:
        raise ToolError("give at least one of first_name, last_name, email or phone_number")
    try:
        payload = UserPatchIn(**new)
    except ValidationError as exc:
        raise ToolError(str(exc)) from exc

    current = {field: getattr(member, field) for field in new}
    bound = Confirmed(
        user.pk, target_id=str(member.pk), action="update_member", changes=new, state=current
    )
    if confirm_token is None:
        return {
            "member": {"id": str(member.pk), "name": member.full_name},
            "changes": {f: {"from": current[f], "to": new[f]} for f in new},
            "confirm_token": issue_confirm_token(bound),
        }

    await use_confirm_token(confirm_token, bound)
    result = await call_view(update_user, user, user_id=str(member.pk), payload=payload)
    return {"member": {"id": result["id"], **{field: result[field] for field in new}}}
