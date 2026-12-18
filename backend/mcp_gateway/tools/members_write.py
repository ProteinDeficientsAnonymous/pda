from typing import Annotated, Any
from uuid import UUID

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field
from users.api import (
    attendance_pause_preview,
    delete_user,
    guidelines_pause_preview,
    update_user,
)
from users.models import MembershipStatus, User
from users.permissions import PermissionKey
from users.schemas import UserPatchIn

from mcp_gateway.confirm import Confirmed, ConfirmToken, issue_confirm_token, use_confirm_token
from mcp_gateway.server import current_user, pda_tool
from mcp_gateway.view_calls import call_view


async def _member(member_id: UUID) -> User:
    try:
        return await User.objects.managed_or_archived().aget(pk=member_id)
    except User.DoesNotExist:
        raise ToolError(f"no member with id {member_id}") from None


@pda_tool(
    PermissionKey.MANAGE_USERS,
    description=(
        "attendance-pause a member (paused=true). paused=false is refused: an attendance pause "
        "lifts only when they check in at an official or club event. "
        "this is the event rqmt pause for members under 2 official or club events in 12 months, "
        "not the guidelines violation pause, which can't be set here. while attendance-paused "
        "they keep tentative access and can still rsvp to official and club events. pausing "
        "drops their rsvps to other upcoming events, takes them off as co-host of any upcoming "
        "event (official and club too) where others host, moves events they host alone back "
        "to draft (guests are told), rescinds their pending co-host invites, and strips their "
        "roles. the first call changes nothing and returns the member, the events affected "
        "(each with a role and outcome: rsvp kept or removed, hosting removed or drafted, "
        "cohost_invite rescinded) and a confirm_token: show "
        "that, get an explicit yes, then call again with the same arguments and the token."
    ),
)
async def set_attendance_pause(
    member_id: Annotated[UUID, Field(description="the member's id, from find_members")],
    paused: Annotated[bool, Field(description="true to pause; false is refused")],
    confirm_token: ConfirmToken = None,
) -> dict[str, Any]:
    user = await current_user()
    member = await _member(member_id)
    summary = {"id": str(member.pk), "name": member.full_name}
    if member.membership_status == MembershipStatus.TENTATIVE:
        raise ToolError(f"{member.full_name} is tentative; only members can be attendance-paused")
    if paused and member.is_attendance_paused:
        raise ToolError(f"{member.full_name} is already attendance-paused; nothing to do")
    if not paused:
        raise ToolError(
            "an attendance pause lifts only when they check in at an official or club event"
        )

    events: list[dict[str, Any]] = []
    if paused:
        preview = await call_view(attendance_pause_preview, user, user_id=member.pk)
        events = preview["events"]
    bound = Confirmed(
        user.pk,
        target_id=str(member.pk),
        action="set_attendance_pause",
        changes=paused,
        state=events,
    )
    if confirm_token is None:
        return {
            "member": summary,
            "paused": paused,
            "events": events,
            "confirm_token": issue_confirm_token(bound),
        }

    await use_confirm_token(confirm_token, bound)
    result = await call_view(
        update_user, user, user_id=str(member.pk), payload=UserPatchIn(attendance_paused=paused)
    )
    return {
        "member": summary,
        "attendance_paused_at": result["attendance_paused_at"],
        "events": events,
    }


@pda_tool(
    PermissionKey.MANAGE_USERS,
    description=(
        "archive a member or a tentative person, like the admin members screen's archive action. they lose access "
        "at once; restoring them takes a new approved join request. archiving drops all their "
        "upcoming rsvps (official and club too), takes them off as co-host where others host, "
        "moves events they host alone back to draft (guests are told), rescinds their pending "
        "co-host invites, and strips their roles. archiving a tentative person also closes their "
        "join request. the first call changes nothing and returns "
        "the member, the events affected (each with a role and outcome), the roles stripped "
        "and a confirm_token: show that, get an explicit yes, then call again with the same "
        "member_id and the token."
    ),
)
async def archive_member(
    member_id: Annotated[UUID, Field(description="the member's id, from find_members")],
    confirm_token: ConfirmToken = None,
) -> dict[str, Any]:
    user = await current_user()
    member = await _member(member_id)
    summary = {"id": str(member.pk), "name": member.full_name}
    if member.is_archived:
        raise ToolError(f"{member.full_name} is already archived; nothing to do")

    # Archiving releases exactly what a guidelines pause does (pause_impact treats them alike).
    preview = await call_view(guidelines_pause_preview, user, user_id=member.pk)
    impact = {"events": preview["events"], "stripped_roles": preview["stripped_roles"]}
    bound = Confirmed(
        user.pk, target_id=str(member.pk), action="archive_member", changes=True, state=impact
    )
    if confirm_token is None:
        return {"member": summary, **impact, "confirm_token": issue_confirm_token(bound)}

    await use_confirm_token(confirm_token, bound)
    await call_view(delete_user, user, user_id=str(member.pk))
    return {"member": summary, "archived": True, **impact}


MAX_BULK_PAUSE = 50


@pda_tool(
    PermissionKey.MANAGE_USERS,
    description=(
        "attendance-pause several members at once (the monthly pass), same effect per member "
        f"as set_attendance_pause. up to {MAX_BULK_PAUSE} member ids. members already "
        "attendance-paused are listed under skipped and left alone. the first call changes "
        "nothing and returns each member with the events affected (role and outcome) and one "
        "confirm_token for the whole batch: show all of it, get an explicit yes, then call "
        "again with the same member_ids and the token. a member whose pause fails is listed "
        "under failed with the reason; the rest still go through."
    ),
)
async def set_attendance_pauses(
    member_ids: Annotated[
        list[UUID],
        Field(
            min_length=1,
            max_length=MAX_BULK_PAUSE,
            description="the members' ids, from find_members",
        ),
    ],
    confirm_token: ConfirmToken = None,
) -> dict[str, Any]:
    user = await current_user()
    if user.pk in member_ids:
        raise ToolError("you can't attendance-pause yourself; drop your own id")
    members = [await _member(member_id) for member_id in dict.fromkeys(member_ids)]
    skipped = [_summary(m) for m in members if m.is_attendance_paused]
    batch = []
    for member in members:
        if member.is_attendance_paused:
            continue
        preview = await call_view(attendance_pause_preview, user, user_id=member.pk)
        batch.append({"member": _summary(member), "events": preview["events"]})
    if not batch:
        raise ToolError("everyone listed is already attendance-paused; nothing to do")
    bound = Confirmed(
        user.pk,
        target_id=",".join(sorted(b["member"]["id"] for b in batch)),
        action="set_attendance_pauses",
        changes=True,
        state=batch,
    )
    if confirm_token is None:
        return {"to_pause": batch, "skipped": skipped, "confirm_token": issue_confirm_token(bound)}

    await use_confirm_token(confirm_token, bound)
    paused, failed = [], []
    for item in batch:
        try:
            await call_view(
                update_user,
                user,
                user_id=item["member"]["id"],
                payload=UserPatchIn(attendance_paused=True),
            )
        except ToolError as exc:
            failed.append({**item["member"], "error": str(exc)})
            continue
        paused.append(item)
    return {"paused": paused, "failed": failed, "skipped": skipped}


def _summary(member: User) -> dict[str, str]:
    return {"id": str(member.pk), "name": member.full_name}
