from datetime import timedelta
from typing import Annotated, Any

from asgiref.sync import sync_to_async
from community.attendance.analytics import QUALIFYING_WINDOW_DAYS
from django.utils import timezone
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field
from users.api import search_users
from users.member_search import (
    MemberFilters,
    MemberSort,
    members_matching,
    unknown_roles,
    with_qualifying_count,
)
from users.member_status import count_members_by_status
from users.models import User
from users.permissions import PermissionKey

from mcp_gateway.server import current_user, pda_tool
from mcp_gateway.view_calls import call_view


@pda_tool(
    PermissionKey.MANAGE_USERS,
    description=(
        "count pda members by status. members only: people who just rsvp'd publicly aren't "
        "counted. total = every member. active, still_onboarding, paused and archived don't "
        "overlap and add up to total (except the rare member deactivated in the django admin): "
        "archived = account deleted, by an admin or by the member themselves; paused = paused by "
        "an admin, not archived; still_onboarding = not paused or archived but hasn't finished "
        "setting up their account yet; active = everyone else, set up and able to use the site. "
        "new_in_period = members whose membership started in the last period_days days, counted "
        "from the later of their latest join request approval and their account creation, "
        "whatever their status now, so it overlaps the other counts."
    ),
)
async def member_totals(
    period_days: Annotated[
        int, Field(ge=1, le=365, description="window for new_in_period, in days back from now")
    ] = 30,
) -> dict[str, Any]:
    since = timezone.now() - timedelta(days=period_days)
    totals = await sync_to_async(count_members_by_status)(since)
    return {**totals, "period_days": period_days, "period_start": since.isoformat()}


_ANNOTATED = ("status", "member_since", "last_qualifying_at", "qualifying_count_12mo")
_FIELDS = ("last_login", "has_joined_whatsapp", "whatsapp_reminder_opt_out")
_CONTACT = ("phone_number", "email")


def _row(user: User, fields: tuple[str, ...]) -> dict[str, Any]:
    values = {f: getattr(user, f) for f in (*_ANNOTATED, *fields)}
    return {"id": str(user.id), "name": user.full_name, **values}


def members_page(
    filters: MemberFilters,
    limit: int,
    offset: int,
    include_contact: bool,
    sort: MemberSort = MemberSort.NEWEST_MEMBER,
) -> dict[str, Any]:
    fields = (*_FIELDS, *_CONTACT) if include_contact else _FIELDS
    now = timezone.now()
    qs = members_matching(filters, now, sort)
    total = qs.count()
    page = with_qualifying_count(qs, now).only("first_name", "last_name", *fields)
    page = page[offset : offset + limit]
    return {
        "members": [_row(u, fields) for u in page],
        "total": total,
        "next_offset": offset + limit if offset + limit < total else None,
    }


@pda_tool(
    PermissionKey.MANAGE_USERS,
    description=(
        "find pda members matching every filter given (filters combine with and), e.g. joined in "
        "the last 60 days and never signed in, or event planners who never attended. "
        "statuses mean the same as in member_totals; by default only members who can sign in "
        "(active and still_onboarding) are listed; tentative people are listed only when status "
        "includes tentative, and member_totals doesn't count them. joined_within_days uses the same membership "
        "start as new_in_period. attendance uses the members analytics screen's definition: a "
        "qualifying event is an official or club event (member-hosted events, event_type community, don't count) that a "
        "host marked the member attended; cancelled, draft and deleted events and events with no "
        "start time never count. rows have id, name, status, member_since, last_login, the "
        "whatsapp flags, last_qualifying_at (start of their latest qualifying event, null if "
        "never) and qualifying_count_12mo (qualifying events starting on or after "
        f"{QUALIFYING_WINDOW_DAYS} days ago, future-dated ones included, as on the analytics "
        "screen); total is the full match count. last_login is the last password or "
        "login-link sign-in: staying signed in doesn't update it, so it isn't a measure of site "
        "use. phone and email are left out unless include_contact is true: only set it when the "
        "user explicitly asks for phone numbers or emails. paged: fetch more with "
        "offset=next_offset, keeping the same filters and sort."
    ),
)
async def find_members(
    filters: MemberFilters | None = None,
    sort: Annotated[
        MemberSort,
        Field(
            description="newest_member: latest membership start first. longest_inactive: longest "
            "since their last qualifying event first, counting from membership start for members "
            "who never attended one"
        ),
    ] = MemberSort.NEWEST_MEMBER,
    include_contact: Annotated[
        bool, Field(description="add phone_number and email; only when explicitly asked for")
    ] = False,
    limit: Annotated[int, Field(ge=1, le=100, description="members per page")] = 50,
    offset: Annotated[
        int, Field(ge=0, le=100_000, description="next_offset from the previous page")
    ] = 0,
) -> dict[str, Any]:
    filters = filters or MemberFilters()
    unknown = await sync_to_async(unknown_roles)(filters.roles or ())
    if unknown:
        raise ToolError(f"unknown roles: {', '.join(unknown)}; use list_roles")
    return await sync_to_async(members_page)(filters, limit, offset, include_contact, sort)


@pda_tool(
    description=(
        "look up members by name or phone number to get their ids, e.g. for invite_to_event. "
        "returns up to 10 matches with id and name; you're never in the results."
    )
)
async def search_members(
    query: Annotated[str, Field(min_length=1, max_length=100, description="name or phone")],
) -> list[dict[str, str]]:
    rows = await call_view(search_users, await current_user(), q=query)
    return [{"id": row["id"], "name": row["full_name"]} for row in rows]
