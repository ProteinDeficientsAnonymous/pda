from collections import defaultdict
from dataclasses import dataclass
from typing import Annotated, Any
from uuid import UUID

from asgiref.sync import sync_to_async
from community.cashapp.import_types import MatchConfidence, PaymentProposal
from community.events.schemas import (
    MAX_BULK_PAYMENT_VERIFY,
    BulkPaymentVerifyIn,
    HostRSVPFundCoveredIn,
)
from community.rsvps.host import set_guest_fund_covered as set_guest_fund_covered_view
from community.rsvps.host import verify_guest_payments as verify_guest_payments_view
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field
from users.permissions import PermissionKey

from mcp_gateway.cashapp_review import (
    LoadedReview,
    gap_out,
    load_cached_review,
    payment_summary,
    proposals_by_confidence,
    rerun_review,
)
from mcp_gateway.confirm import Confirmed, ConfirmToken, issue_confirm_token, use_confirm_token
from mcp_gateway.manual_verify import ManualVerification, manual_rows
from mcp_gateway.server import current_user, pda_tool
from mcp_gateway.tools.events_write import EventRef
from mcp_gateway.view_calls import call_view

_BY_HAND = "a host can verify that guest by hand in the app"

ReviewId = Annotated[
    str, Field(pattern=r"^[0-9a-f]{64}$", description="review_id from review_cashapp_payments")
]


class PaymentAssignment(BaseModel):
    payment_id: str = Field(min_length=1, max_length=200, description="from the review")
    user_ids: list[UUID] = Field(
        min_length=1,
        max_length=50,
        description="guests this payment covers, from that payment's guests or candidates",
    )


def _not_a_proposal(pid: str, loaded: LoadedReview) -> ToolError:
    review = loaded.review
    if any(lead.payment_id == pid for lead in review.amount_mismatch_leads):
        return ToolError(
            f"payment {pid} is an amount mismatch lead (its amount doesn't fit the price), so it "
            f"can't be applied here; {_BY_HAND}"
        )
    if any(row.payment_id == pid for row in review.unreadable_rows):
        return ToolError(f"payment {pid} couldn't be read, so it can't be applied here; {_BY_HAND}")
    return ToolError(f"payment {pid} isn't in this review for the event")


def _people(count: int) -> str:
    return "1 person" if count == 1 else f"{count} people"


def _check_headcount(proposal: PaymentProposal, user_ids: list[str], loaded: LoadedReview) -> None:
    headcount = sum(loaded.guests[uid].headcount for uid in user_ids)
    if proposal.people_high is not None and headcount > proposal.people_high:
        raise ToolError(
            f"payment {proposal.payment_id} (${proposal.amount}) covers at most "
            f"{_people(proposal.people_high)}, but these guests are {_people(headcount)} with "
            "plus-ones; assign fewer guests to it"
        )


def _refuse_non_guests(user_ids: list[str], loaded: LoadedReview) -> None:
    gone = [uid for uid in user_ids if uid not in loaded.guests]
    if gone:
        raise ToolError(
            f"{', '.join(gone)} isn't attending or waitlisted for this event any more, so their "
            f"payment can't be verified; run review_cashapp_payments again"
        )


def _assignment_user_ids(assignment: PaymentAssignment, loaded: LoadedReview) -> list[str]:
    pid = assignment.payment_id
    user_ids = list(dict.fromkeys(str(uid) for uid in assignment.user_ids))
    _refuse_non_guests(user_ids, loaded)
    proposal = next((p for p in loaded.review.proposals if p.payment_id == pid), None)
    if proposal is None:
        raise _not_a_proposal(pid, loaded)
    if proposal.confidence == MatchConfidence.UNMATCHED:
        raise ToolError(f"payment {pid} didn't match any guest, so it can't be applied; {_BY_HAND}")
    allowed = set(proposal.user_ids) | set(proposal.candidate_user_ids)
    outside = [uid for uid in user_ids if uid not in allowed]
    if outside:
        raise ToolError(
            f"payment {pid} can only verify its matched guests or candidates "
            f"({', '.join(sorted(allowed))}), not {', '.join(outside)}"
        )
    _check_headcount(proposal, user_ids, loaded)
    return user_ids


def _selection(assignments: list[PaymentAssignment], loaded: LoadedReview) -> dict[str, list[str]]:
    """return(dict): each assigned guest's user id -> sorted payment ids covering them."""
    payment_ids = [a.payment_id for a in assignments]
    if len(set(payment_ids)) != len(payment_ids):
        raise ToolError("list each payment_id once, with every guest it covers")
    covered: dict[str, list[str]] = defaultdict(list)
    for assignment in assignments:
        for uid in _assignment_user_ids(assignment, loaded):
            covered[uid].append(assignment.payment_id)
    return {uid: sorted(set(pids)) for uid, pids in sorted(covered.items())}


def _to_verify(selection: dict[str, list[str]], loaded: LoadedReview) -> dict[str, list[str]]:
    pending = {uid: pids for uid, pids in selection.items() if uid not in loaded.verified}
    return pending


def _preview(
    loaded: LoadedReview, selection: dict[str, list[str]], pending: dict[str, list[str]], token: str
) -> dict[str, Any]:
    payments = {p.payment_id: payment_summary(p) for p in loaded.review.proposals}
    to_verify = [
        {
            **loaded.person(uid),
            "said_paid": loaded.guests[uid].said_paid,
            "has_plus_one": loaded.guests[uid].has_plus_one,
            "headcount": loaded.guests[uid].headcount,
            "payments": [payments[pid] for pid in pids],
        }
        for uid, pids in pending.items()
    ]
    return {
        "event": loaded.event,
        "to_verify": sorted(to_verify, key=lambda g: (g["name"] or "").lower()),
        "already_verified": [loaded.person(uid) for uid in selection if uid not in pending],
        "confirm_token": token,
    }


def _just_verified(after: LoadedReview, user_id: str) -> dict[str, Any]:
    person = after.person(user_id)
    del person["already_verified"]
    return person


async def _apply(user: Any, event_id: str, plan: "_Plan") -> dict[str, Any]:
    loaded = plan.loaded
    result: dict[str, Any] = {
        "verified_user_ids": [],
        "already_verified_user_ids": [],
        "event_verified_total": None,
    }
    if plan.user_ids:
        payload = BulkPaymentVerifyIn(user_ids=[UUID(uid) for uid in plan.user_ids])
        result = await call_view(
            verify_guest_payments_view, user, event_id=UUID(event_id), payload=payload
        )
    for uid in plan.fund_user_ids:
        await call_view(
            set_guest_fund_covered_view,
            user,
            event_id=UUID(event_id),
            user_id=UUID(uid),
            payload=HostRSVPFundCoveredIn(covered=True),
        )
    fund = [{"user_id": g["user_id"], "name": g["name"]} for g in plan.fund_guests]
    extra = {"fund_covered": fund} if fund else {}
    if loaded is None:
        return {"event_id": event_id, **result, **extra}
    after = await rerun_review(user, loaded)
    grouped = proposals_by_confidence(after)
    return {
        **extra,
        "event": after.event,
        "verified": [_just_verified(after, uid) for uid in result["verified_user_ids"]],
        "already_verified": [after.person(uid) for uid in result["already_verified_user_ids"]],
        "event_verified_total": result["event_verified_total"],
        "gap_list": [gap_out(g) for g in after.review.gap_guests],
        "unplaced_payments": grouped[MatchConfidence.UNMATCHED],
    }


@dataclass
class _Plan:
    event_id: str
    loaded: LoadedReview | None
    selection: dict[str, list[str]]
    pending: dict[str, list[str]]
    rows: list[Any]

    @property
    def by_hand(self) -> list[Any]:
        return [r for r in self.rows if not r["already_verified"]]

    @property
    def fund_user_ids(self) -> list[str]:
        return [r["user_id"] for r in self.rows if r["fund_covered"]]

    @property
    def fund_guests(self) -> list[Any]:
        return [r for r in self.rows if r["fund_covered"]]

    @property
    def user_ids(self) -> list[str]:
        return [*self.pending, *(r["user_id"] for r in self.by_hand)]

    def bound(self, user_pk: Any) -> Confirmed:
        loaded = self.loaded
        return Confirmed(
            user_pk,
            target_id=self.event_id,
            action="verify_payments",
            changes={
                "payments": self.pending,
                "manual": [(r["user_id"], r["reference"]) for r in self.by_hand],
                "fund": self.fund_user_ids,
            },
            state=[
                loaded.review_id if loaded else None,
                sorted(uid for uid in self.selection if loaded and uid in loaded.verified),
                sorted(r["user_id"] for r in self.rows if r["already_verified"]),
            ],
        )

    def preview(self, token: str) -> dict[str, Any]:
        if self.loaded:
            preview = _preview(self.loaded, self.selection, self.pending, token)
        else:
            preview = {
                "event_id": self.event_id,
                "to_verify": [],
                "already_verified": [],
                "confirm_token": token,
            }
        fund = [
            {"user_id": g["user_id"], "name": g["name"], "already_verified": g["already_verified"]}
            for g in self.fund_guests
        ]
        return {
            **preview,
            **({"manual_to_verify": self.by_hand} if self.by_hand else {}),
            **({"fund_covered_guests": fund} if fund else {}),
        }


def _check_inputs(
    assignments: list[PaymentAssignment] | None,
    manual: list[ManualVerification] | None,
    review_id: str | None,
) -> None:
    if not assignments and not manual:
        raise ToolError("send assignments from a review, manual guests, or both")
    if assignments and not review_id:
        raise ToolError("assignments need the review_id from review_cashapp_payments")


async def _plan(
    user: Any,
    event: EventRef,
    review_id: str | None,
    assignments: list[PaymentAssignment] | None,
    manual: list[ManualVerification] | None,
) -> _Plan:
    _check_inputs(assignments, manual, review_id)
    loaded = await load_cached_review(user, event, review_id) if assignments and review_id else None
    selection = _selection(assignments, loaded) if assignments and loaded else {}
    pending = _to_verify(selection, loaded) if loaded else {}
    event_id, rows = await sync_to_async(manual_rows)(user, event, manual) if manual else ("", [])
    plan = _Plan(loaded.event_id if loaded else event_id, loaded, selection, pending, rows)
    if set(selection) & {r["user_id"] for r in rows}:
        raise ToolError("list each guest once, either under a payment or in manual")
    total = len(pending) + len(plan.by_hand) + len(plan.fund_user_ids)
    if not total:
        raise ToolError("everyone listed is already verified; nothing to do")
    if total > MAX_BULK_PAYMENT_VERIFY:
        raise ToolError(f"verify at most {MAX_BULK_PAYMENT_VERIFY} guests at a time")
    return plan


@pda_tool(
    PermissionKey.IMPORT_PAYMENTS,
    description=(
        "mark guests' payments host-verified, after review_cashapp_payments. send the event, the "
        "review_id, and assignments: each confident or unsure payment_id the user approved with "
        "the user_ids it pays for, picked from that payment's guests or candidates (plus-ones "
        "count toward what a payment covers). for a guest whose payment the host saw but isn't in the "
        "csv, pass manual (user_id plus a reference like 'cash app screenshot, sun dec 13'), alone "
        "or with assignments, only for guests the user named; add fund_covered: true when the "
        "financial barriers fund covered that guest (needs manage_users; they still read as payment "
        "verified to everyone else). unplaced payments, amount mismatch leads and "
        "unreadable rows can't be applied: a host verifies those guests by hand in the app. the "
        "first call saves nothing and returns to_verify (each guest with the payment covering "
        "them) and a confirm_token: show that list, get an explicit yes, then call again with the "
        "same arguments and the token. returns who was verified and the updated gap_list."
    ),
)
async def verify_cashapp_payments(
    event: EventRef,
    review_id: ReviewId | None = None,
    assignments: Annotated[list[PaymentAssignment] | None, Field(max_length=500)] = None,
    manual: Annotated[
        list[ManualVerification] | None,
        Field(
            max_length=50,
            description=(
                "guests whose payment the host saw but isn't in the csv (another name, or after "
                "the export): each user_id with a short reference. only guests the user named"
            ),
        ),
    ] = None,
    confirm_token: ConfirmToken = None,
) -> dict[str, Any]:
    user = await current_user()
    plan = await _plan(user, event, review_id, assignments, manual)
    bound = plan.bound(user.pk)
    if confirm_token is None:
        return plan.preview(issue_confirm_token(bound))
    await use_confirm_token(confirm_token, bound)
    return await _apply(user, plan.event_id, plan)
