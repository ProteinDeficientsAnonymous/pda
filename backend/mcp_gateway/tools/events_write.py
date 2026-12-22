from enum import StrEnum
from typing import Annotated, Any
from uuid import UUID

from community.events.crud import create_event as create_event_view
from community.events.crud import get_event as get_event_view
from community.events.crud import update_event as update_event_view
from community.events.helpers import can_edit_event
from community.events.public_rsvper_removal import ineligible_public_rsvper_rsvps
from community.events.schemas import EventPatchIn
from community.models import Event, EventStatus, EventType
from community.validation import Code, raise_validation
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field
from users.models import User

from mcp_gateway.confirm import Confirmed, ConfirmToken, issue_confirm_token, use_confirm_token
from mcp_gateway.event_fields import (
    EventChanges,
    EventFields,
    event_diff,
    event_summary,
    to_event_in,
    to_event_patch,
    update_notes,
)
from mcp_gateway.event_templates import template_slots
from mcp_gateway.server import current_user, pda_tool
from mcp_gateway.view_calls import call_view


class EventAction(StrEnum):
    SAVE = "save"
    PUBLISH = "publish"
    BACKFILL_LEGACY = "backfill_legacy"
    BACKFILL_PARTIFUL = "backfill_partiful"


async def _create(user: User, changes: EventChanges, action: EventAction) -> dict[str, Any]:
    given = {name: getattr(changes, name) for name in changes.model_fields_set}
    if not given.get("title"):
        raise ToolError("a new event needs a title")
    # changes is already validated; construct only fills in the defaults.
    fields = EventFields.model_construct(**given)
    payload = await to_event_in(
        fields,
        user,
        status=EventStatus.DRAFT if action == EventAction.SAVE else EventStatus.ACTIVE,
        is_legacy=action == EventAction.BACKFILL_LEGACY,
        is_partiful_import=action == EventAction.BACKFILL_PARTIFUL,
    )
    return event_summary(await call_view(create_event_view, user, payload))


EventRef = Annotated[str, Field(description="event id (uuid) or slug, e.g. from list_events")]


async def _apply(user: Any, event_id: str, payload: EventPatchIn) -> dict[str, Any]:
    try:
        body = await call_view(update_event_view, user, event_id=UUID(event_id), payload=payload)
    except ToolError as exc:
        if Code.Event.WOULD_REMOVE_NON_MEMBERS not in str(exc):
            raise
        raise ToolError(
            f"nothing was saved: this change would remove non-member rsvps ({exc}). ask the user; "
            "if they agree, preview again with remove_non_member_rsvps true and confirm again."
        ) from exc
    return event_summary(body)


def _refuse_unfilled_slots(event_type: str, description: str) -> None:
    slots = template_slots(description)
    if event_type == EventType.OFFICIAL and slots:
        raise ToolError(f"fill these template slots in the description first: {', '.join(slots)}")


_ELIGIBILITY_FIELDS = frozenset(
    {"event_type", "visibility", "rsvp_enabled", "start_datetime", "end_datetime", "datetime_tbd"}
)


def _non_members_removed(request: Any, event_id: str, payload: EventPatchIn) -> int:
    """Mirrors update_event: count non-member rsvps the edit would remove, on an unsaved copy."""
    event = Event.objects.get(pk=event_id)
    # Same gate as update_event's save, so non-editors never see the count.
    if not can_edit_event(request.auth, event):
        raise_validation(Code.Perm.DENIED, status_code=403, action="update_event")
    if not event.is_public_rsvp_eligible:
        return 0
    for name, value in payload.model_dump(exclude_unset=True).items():
        if name in _ELIGIBILITY_FIELDS:
            setattr(event, name, value)
    return 0 if event.is_public_rsvp_eligible else ineligible_public_rsvper_rsvps(event).count()


_BOUND = (
    "photo_updated_at",
    "co_host_ids",
    "invited_user_ids",
    "invite_permission",
    "rsvp_questions",
)


async def _update(
    user: User,
    event: str,
    changes: EventChanges,
    remove_non_member_rsvps: bool,
    confirm_token: str | None,
) -> dict[str, Any]:
    before = await call_view(get_event_view, user, event_id=event)
    changed = changes.model_dump(mode="json", exclude_unset=True)
    if not changed:
        raise ToolError("no changes given")
    force = {"force": True} if remove_non_member_rsvps else {}
    payload, changed = await to_event_patch(changed, user, **force)
    if before["status"] == EventStatus.DRAFT:
        return await _apply(user, before["id"], payload)
    after = {**before, **changed}
    _refuse_unfilled_slots(after["event_type"], after["description"])
    bound = Confirmed(user.pk, before["id"], "update", [changed, force], event_summary(before))
    if confirm_token is None:
        diff = event_diff(before, changed)
        if not diff:
            raise ToolError("nothing would change: these values match the event already")
        removed = await call_view(_non_members_removed, user, before["id"], payload)
        notes = update_notes(before, changed, removed, remove_non_member_rsvps)
        return {"changes": diff, "notes": notes, "confirm_token": issue_confirm_token(bound)}
    await use_confirm_token(confirm_token, bound)
    return await _apply(user, before["id"], payload)


async def _publish(user: User, event: str, confirm_token: str | None) -> dict[str, Any]:
    body = await call_view(get_event_view, user, event_id=event)
    if body["status"] != EventStatus.DRAFT:
        raise ToolError(f"only drafts can be published; this event is {body['status']}")
    _refuse_unfilled_slots(body["event_type"], body["description"])
    summary = event_summary(body)
    # Publishing notifies co-hosts and invitees, so they're part of what the user approves.
    unseen = {key: sorted(body[key]) if key.endswith("_ids") else body[key] for key in _BOUND}
    bound = Confirmed(user.pk, body["id"], "publish", None, [summary, unseen])
    if confirm_token is None:
        return {**summary, "confirm_token": issue_confirm_token(bound)}
    await use_confirm_token(confirm_token, bound)
    return await _apply(user, body["id"], EventPatchIn(status=EventStatus.ACTIVE))


@pda_tool(
    description=(
        "create, edit or publish a pda event. create: leave event out; it saves a draft only its "
        "hosts can see. before creating: for a walk, ask for anything missing of the meetup spot, "
        "the route (a google maps link) and the food spot. for an official event, call "
        "get_event_options and fill the template's [ALL CAPS] slots without rewording the rest. "
        "after saving, show the user the full summary and ask whether to publish now or keep it "
        "as a draft. to backfill a past event, use a backfill action: it saves as "
        "published right away, off the calendar, without notifying anyone. edit: give event and "
        "only the fields to change, for an event you host. drafts are saved right away. for a "
        "published event, the first call saves nothing and returns a before/after diff, notes on "
        "side effects and a confirm_token: show the diff and notes, get an explicit yes, then "
        "call again with the same changes and the token. editing doesn't notify attendees unless "
        "a note says so. publish: give a draft's event and action publish with no changes, so "
        "members can see it. the first call returns the event summary plus confirm_token: show "
        "the summary, get an explicit yes, then call again with the token."
    )
)
async def edit_event(
    event: Annotated[
        str | None,
        Field(description="event id (uuid) or slug, e.g. from list_events; omit to create one"),
    ] = None,
    changes: Annotated[
        EventChanges | None, Field(description="the new event's fields, or only what changes")
    ] = None,
    action: Annotated[
        EventAction,
        Field(
            description="save: create or edit. publish: publish a draft. backfill_legacy (recorded "
            "for attendance history) and backfill_partiful (ran on partiful): create a past "
            "event; needs manage_events or manage_users"
        ),
    ] = EventAction.SAVE,
    remove_non_member_rsvps: Annotated[
        bool, Field(description="only after the user agreed to remove non-member rsvps")
    ] = False,
    confirm_token: ConfirmToken = None,
) -> dict[str, Any]:
    user = await current_user()
    if action == EventAction.PUBLISH:
        if event is None or changes is not None:
            raise ToolError("save the draft first, then publish it with only event and action")
        return await _publish(user, event, confirm_token)
    if changes is None:
        raise ToolError("no changes given")
    if event is None:
        return await _create(user, changes, action)
    if action != EventAction.SAVE:
        raise ToolError("backfill actions are only for creating an event")
    return await _update(user, event, changes, remove_non_member_rsvps, confirm_token)
