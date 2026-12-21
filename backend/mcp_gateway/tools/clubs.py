from typing import Annotated, Any
from uuid import UUID

from asgiref.sync import sync_to_async
from community.clubs.api import ClubIn, ClubRepsIn
from community.clubs.api import create_club as create_view
from community.clubs.api import delete_club as delete_view
from community.clubs.api import list_club_reps as list_reps_view
from community.clubs.api import list_clubs as list_view
from community.clubs.api import set_club_reps as set_reps_view
from community.clubs.api import update_club as update_view
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field
from users.helpers import visible_name
from users.models import User
from users.permissions import PermissionKey

from mcp_gateway.confirm import Confirmed, ConfirmToken, issue_confirm_token, use_confirm_token
from mcp_gateway.server import current_user, pda_tool
from mcp_gateway.view_calls import call_view


class ClubDetails(BaseModel):
    name: str | None = Field(None, description="e.g. 'book club'")
    requirements: str | None = Field(None, description="who can join; optional")


class RepChanges(BaseModel):
    add_ids: list[UUID] = Field(default_factory=list, description="member ids to add")
    remove_ids: list[UUID] = Field(default_factory=list, description="member ids to remove")


async def _club(user: User, club_id: UUID) -> dict[str, Any]:
    club = next((c for c in await call_view(list_view, user) if c["id"] == str(club_id)), None)
    if club is None:
        raise ToolError(f"no club with id {club_id}")
    return club


@pda_tool(
    description=(
        "list pda clubs (id, name, requirements to join). every club event belongs to one, and "
        "the join form asks applicants which ones they're interested in. if you can manage events, "
        "each club also has its reps: the members who get its monthly event reminders and can "
        "post its events"
    )
)
async def list_clubs() -> list[dict[str, Any]]:
    user = await current_user()
    clubs = await call_view(list_view, user)
    if not await sync_to_async(user.has_permission)(PermissionKey.MANAGE_EVENTS):
        return clubs
    reps = {item["club_id"]: item["reps"] for item in await call_view(list_reps_view, user)}
    return [{**club, "reps": reps.get(club["id"], [])} for club in clubs]


async def _save(user: User, club_id: UUID | None, details: ClubDetails) -> dict[str, Any]:
    name, requirements = details.name, details.requirements
    if club_id is None:
        if not name:
            raise ToolError("a new club needs a name")
        payload = ClubIn(name=name, requirements=requirements or "")
        return await call_view(create_view, user, payload=payload)
    current = await _club(user, club_id)
    payload = ClubIn(
        name=current["name"] if name is None else name,
        requirements=current["requirements"] if requirements is None else requirements,
    )
    return await call_view(update_view, user, club_id=club_id, payload=payload)


async def _delete(user: User, club_id: UUID, confirm_token: str | None) -> dict[str, Any]:
    club = await _club(user, club_id)
    bound = Confirmed(
        user.pk, target_id=str(club_id), action="delete_club", changes=None, state=club
    )
    if confirm_token is None:
        return {"club": club, "confirm_token": issue_confirm_token(bound)}

    await use_confirm_token(confirm_token, bound)
    await call_view(delete_view, user, club_id=club_id)
    return {"deleted": club}


def _named_reps(reps: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [{"id": r["id"], "name": r["full_name"]} for r in reps]


async def _resulting_reps(
    current: list[dict[str, str]], added: list[User], remove_ids: list[UUID], viewer: User
) -> list[dict[str, str]]:
    new = [r for r in current if UUID(r["id"]) not in remove_ids]
    known = {r["id"] for r in new}
    for member in added:
        if str(member.pk) not in known:
            name = (await sync_to_async(visible_name)(member, viewer))[1]
            new.append({"id": str(member.pk), "name": name})
    return new


async def _set_reps(
    user: User, club_id: UUID, reps: RepChanges, confirm_token: str | None
) -> dict[str, Any]:
    add_ids, remove_ids = reps.add_ids, reps.remove_ids
    if not (add_ids or remove_ids):
        raise ToolError("give add_ids and/or remove_ids")
    club = await _club(user, club_id)
    if set(add_ids) & set(remove_ids):
        raise ToolError("a member can't be both added and removed")

    added = {u.pk: u async for u in User.objects.members().filter(pk__in=add_ids)}
    not_members = sorted(str(i) for i in set(add_ids) - added.keys())
    if not_members:
        raise ToolError(f"not members: {', '.join(not_members)}; use find_members")

    entry = next(
        (r for r in await call_view(list_reps_view, user) if r["club_id"] == str(club_id)),
        {"reps": []},
    )
    current = _named_reps(entry["reps"])
    new = await _resulting_reps(current, list(added.values()), remove_ids, user)
    current_ids, new_ids = {r["id"] for r in current}, {r["id"] for r in new}
    if new_ids == current_ids:
        raise ToolError(f"{club['name']} already has exactly those reps; nothing to do")

    summary = {"id": club["id"], "name": club["name"]}
    bound = Confirmed(
        user.pk,
        target_id=str(club_id),
        action="set_club_reps",
        changes=sorted(new_ids),
        state=sorted(current_ids),
    )
    if confirm_token is None:
        return {
            "club": summary,
            "current_reps": current,
            "resulting_reps": new,
            "confirm_token": issue_confirm_token(bound),
        }

    await use_confirm_token(confirm_token, bound)
    result = await call_view(
        set_reps_view,
        user,
        club_id=club_id,
        payload=ClubRepsIn(user_ids=[UUID(i) for i in new_ids]),
    )
    return {"club": summary, "reps": _named_reps(result["reps"])}


@pda_tool(
    PermissionKey.MANAGE_EVENTS,
    description=(
        "add a club, or change, delete or set the reps of one. do one of these per call. details: "
        "without club_id it adds a club (name required); with club_id it changes only the fields "
        "given and saves right away, so show the user the values and get their ok first. "
        "requirements is who can join, shown on the join form next to the name, e.g. 'must be dog "
        "parent // guardian'; an empty string clears it. reps: adding and removing "
        "leaves the club's other reps as they are; member ids come from find_members, and only "
        "members can be reps. reps get the club's monthly event reminder emails and can post its "
        "events. delete=true: its events keep their details but lose their club, and it drops off "
        "the join form. for reps and delete, the first call changes nothing and returns a preview "
        "and a confirm_token: show it, get an explicit yes, then call again with the same "
        "arguments and the token."
    ),
)
async def edit_club(
    club_id: Annotated[
        UUID | None, Field(description="from list_clubs; omit to add a new club")
    ] = None,
    details: Annotated[ClubDetails | None, Field(description="only what changes")] = None,
    reps: Annotated[RepChanges | None, Field(description="reps to add and/or remove")] = None,
    delete: Annotated[bool, Field(description="delete the club")] = False,
    confirm_token: ConfirmToken = None,
) -> dict[str, Any]:
    user = await current_user()
    if [details is not None, reps is not None, delete].count(True) != 1:
        raise ToolError("do one thing per call: give details, reps or delete")
    if details is not None:
        return await _save(user, club_id, details)
    if club_id is None:
        raise ToolError("give club_id, from list_clubs")
    if reps is not None:
        return await _set_reps(user, club_id, reps, confirm_token)
    return await _delete(user, club_id, confirm_token)
