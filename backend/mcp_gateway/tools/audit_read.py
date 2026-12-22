from typing import Annotated, Any

from audit.api import MAX_LIMIT, MAX_OFFSET, AuditLogFilters, AuditLogQuery, list_audit_log
from pydantic import ConfigDict, Field
from users.permissions import PermissionKey

from mcp_gateway.server import current_user, pda_tool
from mcp_gateway.view_calls import call_view


class AuditHistoryFilters(AuditLogFilters):
    model_config = ConfigDict(extra="forbid")


@pda_tool(
    PermissionKey.VIEW_AUDIT_LOG,
    description=(
        "read the pda audit log, newest first: who did what to whom and when. filters combine "
        "with and. for what happened to a member and who did it, pass filters.member_id (from "
        "find_members or search_members): that covers entries targeting their account plus any "
        "entry naming them in details.user_id (join requests, rsvps, payments, one-member "
        "attendance marks; bulk attendance marks name no member). "
        "for recent actions by an admin, pass filters.actor_id. each entry has "
        "action (e.g. join_request_approved, user_paused, user_attendance_paused, "
        "user_archived, user_reactivated; calendar_feed_fetched and calendar_feed_blocked show "
        "a member's calendar app polling their feed, at most daily), actor_label (who did it; "
        "anonymous for public forms, feed fetches and failed sign-ins), target_type and target_id (what it was done to), details (names, "
        "user_id and other context) and created_at. paged: fetch more with offset=next_offset, "
        "keeping the same filters. next_offset is null at the end and past offset 100000; if "
        "total is still higher, narrow the filters (e.g. until) to reach older entries."
    ),
)
async def audit_history(
    filters: AuditHistoryFilters | None = None,
    limit: Annotated[int, Field(ge=1, le=MAX_LIMIT, description="entries per page")] = 50,
    offset: Annotated[
        int, Field(ge=0, le=MAX_OFFSET, description="next_offset from the previous page")
    ] = 0,
) -> dict[str, Any]:
    query = AuditLogQuery(
        **(filters or AuditHistoryFilters()).model_dump(), limit=limit, offset=offset
    )
    return await call_view(list_audit_log, await current_user(), params=query)
