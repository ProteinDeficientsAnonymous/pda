import logging
import re
from types import SimpleNamespace
from typing import Annotated, Any

from asgiref.sync import sync_to_async
from community.models import WhatsAppGroupNumber
from config.audit import AuditTarget, AuditTargetType, audit_log, mark_request_via_mcp
from pydantic import Field
from users.models import User
from users.permissions import PermissionKey
from users.phone import normalize_phone_number

from mcp_gateway.server import current_user, pda_tool

E164 = re.compile(r"\+[1-9]\d{6,14}")


def _remove(actor: User, person: str) -> dict[str, Any]:
    phone = normalize_phone_number(person)
    if E164.fullmatch(phone):
        rows = list(WhatsAppGroupNumber.objects.filter(phone_number=phone))
    else:
        rows = list(WhatsAppGroupNumber.objects.filter(name__iexact=person))
    if len(rows) > 1:
        return {
            "person": person,
            "result": "ambiguous",
            "candidates": [{"id": str(r.pk), "name": r.name} for r in rows],
        }
    if not rows:
        return {"person": person, "result": "not_found"}
    row_id = str(rows[0].pk)
    rows[0].delete()
    request = SimpleNamespace(auth=actor)
    mark_request_via_mcp(request)
    audit_log(
        logging.INFO,
        "whatsapp_group_number_removed",
        request,
        target=AuditTarget(AuditTargetType.WHATSAPP_GROUP_NUMBER, row_id),
    )
    return {"person": person, "result": "removed", "id": row_id}


@pda_tool(
    PermissionKey.MANAGE_USERS,
    description=(
        "take numbers off the list of people in the whatsapp group who have no site account "
        "(this does not touch whatsapp itself or members), once they left or were removed from "
        "the group. each person is a phone number or the name stored with it. per person: "
        "removed, not_found (not on the list: they may be a member, see find_members) or "
        "ambiguous (several share that name: ask the user for the phone number instead). "
        "nothing is guessed. only for people the user said left."
    ),
)
async def remove_whatsapp_only_numbers(
    people: Annotated[
        list[str], Field(min_length=1, max_length=50, description="phone numbers or names")
    ],
) -> dict[str, Any]:
    actor = await current_user()
    results = [await sync_to_async(_remove)(actor, p.strip()) for p in people]
    return {"results": results}
