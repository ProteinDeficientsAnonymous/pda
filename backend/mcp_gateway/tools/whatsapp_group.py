import logging
import re
from types import SimpleNamespace
from typing import Annotated, Any
from uuid import UUID

from asgiref.sync import sync_to_async
from community.models import WhatsAppGroupNumber
from config.audit import AuditTarget, AuditTargetType, audit_log, mark_request_via_mcp
from django.db.models import Q, Value
from django.db.models.functions import Concat, Trim
from pydantic import Field
from users.api import update_user
from users.models import User
from users.permissions import PermissionKey
from users.phone import normalize_phone_number
from users.schemas import UserPatchIn

from mcp_gateway.server import current_user, pda_tool
from mcp_gateway.view_calls import call_view

E164 = re.compile(r"\+[1-9]\d{6,14}")


def _audit(actor: User, action: str, target_id: str, details: dict[str, Any]) -> None:
    request = SimpleNamespace(auth=actor)
    mark_request_via_mcp(request)
    audit_log(
        logging.INFO,
        action,
        request,
        target=AuditTarget(AuditTargetType.WHATSAPP_GROUP_NUMBER, target_id, details),
    )


def _as_uuid(value: str) -> UUID | None:
    try:
        return UUID(value)
    except ValueError:
        return None


def _match(person: str) -> tuple[list[WhatsAppGroupNumber], list[User]]:
    """Rows and members matching a phone number, an id, or a full name."""
    phone = normalize_phone_number(person)
    if E164.fullmatch(phone):
        rows_q, members_q = Q(phone_number=phone), Q(phone_number=phone)
    elif (pk := _as_uuid(person)) is not None:
        rows_q, members_q = Q(pk=pk), Q(pk=pk)
    else:
        rows_q = Q(name__iexact=person)
        members_q = Q(full__iexact=person)
    members = (
        User.objects.members_or_archived()
        .annotate(full=Trim(Concat("first_name", Value(" "), "last_name")))
        .filter(members_q)
    )
    return list(WhatsAppGroupNumber.objects.filter(rows_q)), list(members)


def _candidates(rows: list[WhatsAppGroupNumber], members: list[User]) -> list[dict[str, str]]:
    return [{"kind": "table_row", "id": str(r.pk), "name": r.name} for r in rows] + [
        {"kind": "member", "id": str(m.pk), "name": m.full_name} for m in members
    ]


def _resolve(person: str) -> tuple[str, Any]:
    rows, members = _match(person)
    if len(rows) + len(members) > 1:
        return "ambiguous", _candidates(rows, members)
    if rows:
        return "row", rows[0]
    if members:
        return "member", members[0]
    return "not_found", None


async def _remove(actor: User, person: str) -> dict[str, Any]:
    kind, found = await sync_to_async(_resolve)(person)
    if kind == "ambiguous":
        return {"person": person, "result": "ambiguous", "candidates": found}
    if kind == "not_found":
        return {"person": person, "result": "not_found"}
    if kind == "row":
        row_id = str(found.pk)
        await found.adelete()
        await sync_to_async(_audit)(actor, "whatsapp_group_number_removed", row_id, {})
        return {"person": person, "result": "removed_from_table", "id": row_id}
    if not found.has_joined_whatsapp:
        return {"person": person, "result": "already_not_tracked", "id": str(found.pk)}
    await call_view(
        update_user, actor, user_id=str(found.pk), payload=UserPatchIn(has_joined_whatsapp=False)
    )
    return {"person": person, "result": "cleared_member_flag", "id": str(found.pk)}


@pda_tool(
    PermissionKey.MANAGE_USERS,
    description=(
        "record that people left or were removed from the community whatsapp group. each person "
        "is a phone number, a full name or an id (from a previous ambiguous result). a number "
        "in the no-account table is deleted from it; a member with has_joined_whatsapp has it "
        "cleared. returns one result per person: removed_from_table, cleared_member_flag, "
        "already_not_tracked, not_found, or ambiguous (with candidates: ask which, then retry "
        "with the candidate's id). nothing is guessed. only call it for people the user said "
        "left."
    ),
)
async def remove_from_whatsapp(
    people: Annotated[
        list[str],
        Field(min_length=1, max_length=50, description="phone numbers, full names or ids"),
    ],
) -> dict[str, Any]:
    actor = await current_user()
    return {"results": [await _remove(actor, person.strip()) for person in people]}


def _add(actor: User, phone: str, name: str) -> dict[str, Any]:
    canonical = normalize_phone_number(phone)
    if not E164.fullmatch(canonical):
        return {"result": "invalid_number"}
    member = User.objects.members_or_archived().filter(phone_number=canonical).first()
    if member is not None:
        return {
            "result": "is_member",
            "id": str(member.pk),
            "has_joined_whatsapp": member.has_joined_whatsapp,
        }
    row, created = WhatsAppGroupNumber.objects.get_or_create(
        phone_number=canonical, defaults={"name": name[:150]}
    )
    if not created:
        return {"result": "already_loaded", "id": str(row.pk)}
    _audit(actor, "whatsapp_group_number_added", str(row.pk), {})
    return {"result": "added", "id": str(row.pk)}


@pda_tool(
    PermissionKey.MANAGE_USERS,
    description=(
        "record a number that is in the community whatsapp group but has no site account. "
        "result is added, already_loaded, invalid_number (unparseable: nothing stored; bare "
        "digits are read as US) or is_member (they have an account: use find_members and the "
        "member's has_joined_whatsapp flag instead; nothing stored)."
    ),
)
async def add_to_whatsapp_group(
    phone: Annotated[str, Field(min_length=1, max_length=30, description="phone number")],
    name: Annotated[str, Field(max_length=150, description="their name, if known")] = "",
) -> dict[str, Any]:
    return await sync_to_async(_add)(await current_user(), phone, name.strip())
