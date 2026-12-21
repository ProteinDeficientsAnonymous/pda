"""Events CRUD endpoints."""

import logging
from uuid import UUID

from config.audit import AuditTarget, AuditTargetType, audit_log
from config.auth import gated_jwt
from config.media_proxy import media_path
from config.ratelimit import rate_limit
from django.db import transaction
from django.utils import timezone
from ninja import Query, Router
from ninja.responses import Status
from notifications.service import broadcast_event_created
from pydantic import BaseModel
from users.helpers import visible_display_name
from users.permissions import PermissionKey

from community.attendance.shared import require_permission
from community.cohosts.invite_helpers import reject_non_member_cohosts
from community.events._field_validators import check_rsvp_deadline
from community.events._transitions import handle_status_update, set_event_participants
from community.events._type_tag import enforce_type_tag_permission
from community.events._update import (
    apply_field_updates,
    guard_can_edit_event,
    promote_if_spots_opened,
)
from community.events.club_field import resolve_event_club
from community.events.helpers import (
    broadcast_capacity_change,
    build_guest_list,
    event_out,
    event_rsvp_payload,
    invited_payload,
    is_cohost,
    is_invalid_typed_visibility,
    reload_event_or_404,
    set_event_tags,
    validated_event_format,
)
from community.events.limited_access import (
    event_viewer_for,
    is_limited,
)
from community.events.listing import (
    EventListQuery,
    build_events_queryset,
    event_list_out,
    filter_invite_only,
    filter_scope,
    filter_window,
    list_count_annotations,
)
from community.events.official_defaults import apply_official_defaults
from community.events.price import parse_price
from community.events.public_rsvper_removal import (
    email_removed_public_rsvpers,
    guard_or_remove_ineligible_public_rsvpers,
)
from community.events.read_visibility import enforce_event_read_visibility
from community.events.rsvp_question_schemas import validate_event_rsvp_question
from community.events.schemas import (
    EventIn,
    EventListOut,
    EventOut,
    EventPatchIn,
    RSVPGuestOut,
)
from community.events.viewer import resolve_event_viewer
from community.models import (
    Event,
    EventRsvpQuestion,
    EventStatus,
    EventType,
    is_official_or_club,
    parse_event_ref,
)
from community.paypal.eligibility import ensure_paypal_allowed
from community.rsvps.answers import can_see_guest_questionnaire_responses
from community.rsvps.host_auto import auto_rsvp_host, auto_rsvp_hosts
from community.rsvps.serialize import with_guest_photos
from community.rsvps.status_emails import email_promoted_users
from community.shared import ErrorOut, authenticated_user, optional_jwt
from community.validation import Code, raise_validation

router = Router()


def _validate_event_datetimes(start, end, datetime_tbd: bool, *, check_past: bool = True) -> None:
    """Raise ValidationException if datetime fields are invalid."""
    if start is None:
        if not datetime_tbd:
            raise_validation(Code.Event.START_DATETIME_REQUIRED_UNLESS_TBD, field="start_datetime")
        return
    if end is not None and end <= start:
        raise_validation(Code.Event.END_BEFORE_START, field="end_datetime")
    if check_past and not datetime_tbd and start < timezone.now():
        raise_validation(Code.Event.START_DATETIME_MUST_BE_FUTURE, field="start_datetime")


@router.get("/events/", response={200: list[EventListOut], 403: ErrorOut}, auth=optional_jwt)
def list_events(request, params: Query[EventListQuery]):
    """start/end bound a calendar window; include_imported=false drops partiful/legacy rows."""
    auth_user = authenticated_user(request.auth)
    is_authed = auth_user is not None
    status = params.status

    if (params.hosted or status in (EventStatus.CANCELLED, EventStatus.DRAFT)) and not is_authed:
        raise_validation(Code.Event.AUTH_REQUIRED, status_code=403)

    events = filter_invite_only(
        build_events_queryset(status, auth_user, is_authed), auth_user, status
    )
    events = filter_window(events, params.start, params.end, params.include_imported)
    events = filter_scope(events, auth_user, params.hosted, params.upcoming)
    return Status(
        200,
        [event_list_out(e, auth_user, is_authed) for e in events],
    )


def _get_visible_event(request, event_id: str):
    ref = parse_event_ref(event_id)
    try:
        event = (
            Event.objects.select_related("created_by", "club")
            .prefetch_related("co_hosts", "tags", "rsvp_questions", "poll")
            .annotate(**list_count_annotations())
            .get(ref.as_q())
        )
    except Event.DoesNotExist:
        raise_validation(Code.Event.NOT_FOUND, status_code=404)
    viewer = event_viewer_for(resolve_event_viewer(request, event), event)
    enforce_event_read_visibility(event, viewer)
    return event, viewer


class EventGuestsOut(BaseModel):
    guests: list[RSVPGuestOut] = []
    invited_user_ids: list[str] = []
    invited_user_names: list[str] = []
    invited_user_photo_urls: list[str] = []


def _event_guests_out(event: Event, requesting_user=None) -> EventGuestsOut:
    co_hosts = list(event.co_hosts.all())
    creator = event.created_by
    auth_user = authenticated_user(requesting_user)
    co_host_ids = {str(u.id) for u in co_hosts}
    viewer_is_cohost = is_cohost(auth_user, co_host_ids)
    payment_status_visible = viewer_is_cohost
    responses_visible = can_see_guest_questionnaire_responses(auth_user, creator, co_host_ids)
    all_rsvps, _status, _paid, can_see_guests = event_rsvp_payload(
        event, auth_user, viewer_is_cohost, responses_visible
    )
    invited, _count = invited_payload(event, auth_user, creator, co_host_ids, all_rsvps)
    guests = with_guest_photos(
        (
            build_guest_list(
                all_rsvps,
                viewer_is_cohost,
                auth_user,
                payment_status_visible,
                include_questionnaire_responses=responses_visible,
            )
            if can_see_guests
            else []
        ),
        all_rsvps,
        all_photos=True,
    )
    return EventGuestsOut(
        guests=guests,
        invited_user_ids=[str(u.id) for u in invited],
        invited_user_names=[visible_display_name(u, auth_user) for u in invited],
        invited_user_photo_urls=[media_path(u.profile_photo) for u in invited],
    )


@router.get(
    "/events/{event_id}/",
    response={200: EventOut, 403: ErrorOut, 404: ErrorOut},
    auth=optional_jwt,
)
def get_event(request, event_id: str):
    """Guest photo_urls are signed only for five preview avatars; GET /events/{id}/guests/ for the rest."""
    event, viewer = _get_visible_event(request, event_id)
    return Status(200, event_out(event, viewer))


@router.get(
    "/events/{event_id}/guests/",
    response={200: EventGuestsOut, 403: ErrorOut, 404: ErrorOut},
    auth=optional_jwt,
)
def get_event_guests(request, event_id: str):
    """Full signed guest and invited photos, same visibility as event detail."""
    event, viewer = _get_visible_event(request, event_id)
    return Status(200, _event_guests_out(event, viewer))


def _guard_imported(request, payload: EventIn) -> bool:
    if payload.is_imported:
        require_permission(
            request,
            "create_imported_event",
            PermissionKey.MANAGE_EVENTS,
            PermissionKey.MANAGE_USERS,
        )
    return payload.is_imported


def _announce_created(request, event: Event) -> None:
    # Backfilled records skip this: no calendar ping, and a host rsvp would count as attendance.
    auto_rsvp_host(event, request.auth)
    if event.status == EventStatus.ACTIVE:
        transaction.on_commit(lambda: broadcast_event_created(event))


@router.post(
    "/events/",
    response={201: EventOut, 400: ErrorOut, 403: ErrorOut, 429: ErrorOut},
    auth=gated_jwt,
)
@rate_limit(key_func=lambda r: str(r.auth.pk), rate="10/d")
def create_event(request, payload: EventIn):
    # Any authenticated member can create community or draft events.
    # Official/club events require their respective tag permission.
    # Subsequent draft saves use PATCH (no rate limit hit).
    if is_limited(request.auth):
        raise_validation(Code.Event.PERM_DENIED, status_code=403, action="create_event")
    if payload.status not in (EventStatus.ACTIVE, EventStatus.DRAFT):
        raise_validation(Code.Event.INVALID_CREATE_STATUS, field="status", status_code=400)

    enforce_type_tag_permission(
        request, payload.event_type, "create_event", club_id=payload.club_id
    )
    imported = _guard_imported(request, payload)

    if is_invalid_typed_visibility(payload.event_type, payload.visibility):
        raise_validation(Code.Event.OFFICIAL_MUST_BE_PUBLIC, status_code=400)

    event_format = validated_event_format(payload.event_format, payload.event_type)
    ensure_paypal_allowed(payload.accept_paypal, payload.event_type)

    if payload.allow_plus_ones and is_official_or_club(payload.event_type):
        raise_validation(Code.Event.OFFICIAL_NO_PLUS_ONES, status_code=400)

    # Drafts can save without a start_datetime (see #357). But if a start IS
    # provided, the same rules apply as for any event — must be in the future,
    # end must be after start.
    if not (payload.status == EventStatus.DRAFT and payload.start_datetime is None):
        _validate_event_datetimes(
            payload.start_datetime,
            payload.end_datetime,
            payload.datetime_tbd,
            check_past=not imported,
        )

    check_rsvp_deadline(payload.rsvp_deadline, payload.start_datetime, payload.datetime_tbd)

    for question in payload.rsvp_questions:
        validate_event_rsvp_question(question)
    reject_non_member_cohosts(payload.co_host_ids)
    club = resolve_event_club(payload.event_type, payload.club_id)

    event = Event.objects.create(
        title=payload.title,
        description=payload.description,
        start_datetime=payload.start_datetime,
        end_datetime=payload.end_datetime,
        location=payload.location,
        location_detail=payload.location_detail,
        latitude=payload.latitude,
        longitude=payload.longitude,
        whatsapp_link=payload.whatsapp_link,
        partiful_link=payload.partiful_link,
        other_link=payload.other_link,
        price=parse_price(payload.price),
        price_note=payload.price_note,
        venmo_link=payload.venmo_link,
        cashapp_link=payload.cashapp_link,
        zelle_info=payload.zelle_info,
        accept_paypal=payload.accept_paypal,
        rsvp_enabled=payload.rsvp_enabled,
        datetime_tbd=payload.datetime_tbd,
        allow_plus_ones=payload.allow_plus_ones,
        max_attendees=payload.max_attendees,
        rsvp_deadline=payload.rsvp_deadline,
        event_type=payload.event_type,
        club=club,
        event_format=event_format,
        visibility=payload.visibility,
        invite_permission=payload.invite_permission,
        status=payload.status,
        is_legacy=payload.is_legacy,
        is_partiful_import=payload.is_partiful_import,
        created_by=request.auth,
    )
    set_event_participants(request, event, payload.co_host_ids)
    set_event_tags(event, payload.tag_ids)
    EventRsvpQuestion.objects.bulk_create(
        [
            EventRsvpQuestion(
                event=event,
                label=question.label,
                field_type=question.field_type,
                options=question.options,
                option_prices=question.option_prices,
                required=question.required,
                display_order=display_order,
            )
            for display_order, question in enumerate(payload.rsvp_questions)
        ]
    )
    apply_official_defaults(event)
    if not imported:
        _announce_created(request, event)
    audit_log(
        logging.INFO,
        "event_created_draft" if event.is_draft else "event_created",
        request,
        target=AuditTarget(
            type=AuditTargetType.EVENT,
            id=str(event.id),
            details={
                "title": event.title,
                "event_type": event.event_type,
                "visibility": event.visibility,
                "status": event.status,
            },
        ),
    )
    return Status(201, event_out(event, request.auth))


def _announce_rsvp_changes(
    request, event: Event, promoted_user_ids: list[str], *, hosts_rsvped: bool
) -> None:
    if promoted_user_ids or hosts_rsvped:
        broadcast_capacity_change(event.id, exclude_user_ids={str(request.auth.pk)})
    email_promoted_users(request, event, promoted_user_ids)


@router.patch(
    "/events/{event_id}/",
    response={200: EventOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
    auth=gated_jwt,
)
def update_event(request, event_id: UUID, payload: EventPatchIn):
    try:
        event = (
            Event.objects.select_related("created_by", "club")
            .prefetch_related("co_hosts", "invited_users", "rsvps__user", "tags", "rsvp_questions")
            .get(id=event_id)
        )
    except Event.DoesNotExist:
        raise_validation(Code.Event.NOT_FOUND, status_code=404)

    if event.is_deleted:
        raise_validation(Code.Event.NOT_FOUND, status_code=404)

    guard_can_edit_event(request, event, event_id)

    updates = payload.model_dump(exclude_unset=True)
    new_status = updates.pop("status", None)
    notify_attendees = updates.pop("notify_attendees", False) or False
    force = updates.pop("force", False) or False
    # Checked before status transitions, which have their own attendee notifications.
    was_eligible = event.is_public_rsvp_eligible
    old_max_attendees = event.max_attendees
    was_official_or_club = is_official_or_club(event.event_type)
    was_official = event.event_type == EventType.OFFICIAL
    removed_user_ids: list[str] = []
    promoted_user_ids: list[str] = []

    # Field edits before the transition so publish validates the corrected date.
    with transaction.atomic():
        apply_field_updates(request, event, event_id, updates)
        apply_official_defaults(event, was_official=was_official)

        if was_eligible and not event.is_public_rsvp_eligible:
            removed_user_ids = guard_or_remove_ineligible_public_rsvpers(event, force)

        if new_status is not None:
            early = handle_status_update(request, event, new_status, notify_attendees)
            if early is not None:
                return early

        promoted_user_ids = promote_if_spots_opened(event, updates, old_max_attendees)
        hosts_rsvped = not was_official_or_club and auto_rsvp_hosts(event)

    email_removed_public_rsvpers(request, event, removed_user_ids)
    _announce_rsvp_changes(request, event, promoted_user_ids, hosts_rsvped=hosts_rsvped)

    return Status(200, event_out(reload_event_or_404(event_id), request.auth))
