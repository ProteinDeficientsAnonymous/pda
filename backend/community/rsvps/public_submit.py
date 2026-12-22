import logging
from enum import StrEnum
from typing import NoReturn

from config.audit import AuditTarget, AuditTargetType, audit_log, audit_log_before_raise
from config.ratelimit import client_ip, rate_limit
from django.core.cache import caches
from django.db import DatabaseError, IntegrityError, transaction
from ninja import Router
from ninja.responses import Status
from notifications.email_helpers import send_rsvp_confirmation_email, send_rsvp_manage_link_email
from notifications.email_sender import get_email_sender
from notifications.service import notify_rsvp_status_changed
from pydantic import BaseModel, EmailStr, Field
from users.models import SIGN_IN_STATUSES, PublicRsvpToken, User, status_change_stamp
from users.phone import PUBLIC_FORM_PHONE_REGION, validate_phone

from community._phone_check_audit import PhoneCheck, audit_phone_check
from community.events.helpers import broadcast_capacity_change, event_out
from community.events.rsvp_question_schemas import RsvpAnswer
from community.field_limits import FieldLimit
from community.models import Event, RSVPStatus
from community.rsvps._failure_audit import audit_rsvp_failure
from community.rsvps.member import (
    RsvpApply,
    apply_rsvp_in_transaction,
    payment_audit_details,
    post_rsvp_comment,
    validate_rsvp_status,
)
from community.rsvps.public_shared import (
    PublicRsvpOut,
    PublicRsvpStateOut,
    email_details,
    load_public_rsvp_event,
    log_email_failure,
    manage_rsvp_url,
    reject_if_rejected_applicant,
)
from community.rsvps.status_emails import email_promoted_users
from community.shared import ErrorOut, validate_display_name
from community.validation import Code, ValidationException, raise_validation

router = Router()


class PublicRsvpIn(BaseModel):
    first_name: str = Field(max_length=FieldLimit.FIRST_NAME)
    last_name: str = Field(default="", max_length=FieldLimit.LAST_NAME)
    email: EmailStr
    phone_number: str = Field(max_length=FieldLimit.PHONE)
    status: str = Field(max_length=FieldLimit.CHOICE)
    has_plus_one: bool = False
    paid_confirmed: bool = False
    comment: str | None = Field(default=None, max_length=FieldLimit.SHORT_TEXT)
    questionnaire_responses: dict[str, RsvpAnswer] = Field(
        default_factory=dict,
        description="Question UUID to answer; checkbox answers are a list of ticked options.",
    )
    # Honeypot: hidden field humans never fill in. A non-empty value is spam.
    website: str = Field(default="", max_length=FieldLimit.DISPLAY_NAME)


class PublicRsvpPhoneStatus(StrEnum):
    MEMBER = "member"
    NON_MEMBER = "non_member"
    NEW = "new"


class PublicRsvpPhoneCheckIn(BaseModel):
    phone_number: str = Field(max_length=FieldLimit.PHONE)


class PublicRsvpPhoneCheckOut(BaseModel):
    status: PublicRsvpPhoneStatus


def _public_rsvp_decoy(event: Event, status: str, has_plus_one: bool) -> PublicRsvpOut:
    """Mimic a real submission's shape (no rows created, no email) so bots register success."""
    return PublicRsvpOut(
        event=event_out(event, None),
        rsvp=PublicRsvpStateOut(status=status, has_plus_one=has_plus_one),
        rsvp_token="",
    )


def _audit_email_collision(request, email: str) -> None:
    audit_log_before_raise(
        logging.WARNING,
        "public_rsvp_email_collision",
        request,
        target=AuditTarget(details={"email": email}),
    )


def _reject_email_collision(request, email: str) -> NoReturn:
    """Generic rejection — a distinct code here would be an account-existence oracle (Issue 1001)."""
    _audit_email_collision(request, email)
    raise_validation(Code.Event.RSVP_COULD_NOT_BE_CREATED, status_code=409)


_EMAIL_COLLISION_REVEALS_PER_HOUR = 3


def _email_collision_reveal_allowed(owner: User) -> bool:
    """Per-account cap on the specific collision codes, so the form can't sweep a list of emails."""
    key = f"rsvp-email-collision:{owner.pk}"
    try:
        count = _ratelimit_cache.get(key, 0) + 1
        _ratelimit_cache.set(key, count, timeout=3600)
    except DatabaseError:
        return False
    return count <= _EMAIL_COLLISION_REVEALS_PER_HOUR


def _redirect_email_collision(request, email: str, phone: str) -> None:
    """A new phone with an email already on file: ask them to check the phone; a member can also sign in.

    Runs before the RSVP transaction so the per-account count survives the 409.
    """
    if User.objects.filter(phone_number=phone).exists():
        return
    owner = User.objects.filter(email__iexact=email, archived_at__isnull=True).first()
    if owner is None or not _email_collision_reveal_allowed(owner):
        return
    _audit_email_collision(request, email)
    if owner.membership_status in SIGN_IN_STATUSES:
        raise_validation(Code.Event.EMAIL_HAS_ACCOUNT, status_code=409)
    raise_validation(Code.Event.EMAIL_ON_OTHER_RSVP, status_code=409)


def _create_public_rsvper(
    request, first_name: str, last_name: str, email: str, phone: str
) -> tuple[User, bool]:
    """Get-or-create the public rsvper User keyed on the unique phone number."""
    defaults = {"first_name": first_name, "last_name": last_name}
    try:
        with transaction.atomic():
            user, created = User.objects.get_or_create(
                phone_number=phone,
                defaults={**defaults, "email": email or None, **status_change_stamp(None)},
            )
    except IntegrityError:
        _reject_email_collision(request, email)
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])
    return user, created


def _resolve_public_rsvper(
    *, request, first_name: str, last_name: str, email: str, phone: str
) -> tuple[User, bool]:
    """Resolve (or create) the public rsvper User backing this RSVP.

    Identity is the phone alone; an email match only enforces uniqueness, never
    grounds to adopt that row (Issue 1029). Must run inside the surrounding transaction.

    return(tuple[User, bool]): the resolved user, and whether it was newly created.
    """
    phone_match = User.objects.filter(phone_number=phone).first()
    email_match = User.objects.filter(email__iexact=email).first() if email else None

    if phone_match and not phone_match.can_use_public_rsvp:
        raise_validation(Code.Event.MEMBER_CONTACT_MUST_SIGN_IN, status_code=409)

    if email_match and email_match.pk != (phone_match.pk if phone_match else None):
        _reject_email_collision(request, email)

    if phone_match:
        user, created = phone_match, False
    else:
        user, created = _create_public_rsvper(request, first_name, last_name, email, phone)
    # A concurrent submit can create the account after _refuse_phone_with_email looked.
    if not created and user.email:
        raise_validation(Code.Event.RSVP_LINK_EMAILED, status_code=409)
    return user, created


def _send_confirmation_email(
    request, event: Event, user: User, token_str: str, waitlisted: bool
) -> None:
    """Best-effort confirmation email. A send failure must NOT roll back the RSVP."""
    if not user.email:
        return
    try:
        result = send_rsvp_confirmation_email(
            sender=get_email_sender(),
            details=email_details(event, user, token_str),
            waitlisted=waitlisted,
        )
        if not result.success:
            raise RuntimeError(result.error or "send returned failure")
    except Exception as exc:
        log_email_failure(request, event, user, exc)


_RECOGNIZED_EMAIL_COOLDOWN_SECONDS = 300

_ratelimit_cache = caches["ratelimit"]


def _cooldown_already_active(request, user: User, cooldown_key: str) -> bool:
    """True only on a genuine cooldown hit; a cache DB error must not be treated as one."""
    try:
        return not _ratelimit_cache.add(
            cooldown_key, True, timeout=_RECOGNIZED_EMAIL_COOLDOWN_SECONDS
        )
    except DatabaseError as exc:
        audit_log(
            logging.WARNING,
            "public_rsvp_cooldown_cache_error",
            request,
            target=AuditTarget(
                type=AuditTargetType.USER, id=str(user.pk), details={"error": str(exc)}
            ),
        )
        return False


def _send_recognized_login_link(request, user: User) -> None:
    """Email a returning non-member their manage link; best-effort, failures don't block the response."""
    cooldown_key = f"rsvp-phone-check-email:{user.pk}"
    if _cooldown_already_active(request, user, cooldown_key):
        # Per-user cooldown, not just per-IP rate limiting: stops a bare phone-number
        # probe from spamming an unverified inbox or repeatedly extending the token.
        return
    token = PublicRsvpToken.issue_or_extend(user)
    manage_url = manage_rsvp_url(token.token)
    try:
        result = send_rsvp_manage_link_email(
            sender=get_email_sender(),
            to=user.email,
            display_name=user.first_name,
            manage_url=manage_url,
        )
        if not result.success:
            raise RuntimeError(result.error or "send returned failure")
    except Exception as exc:
        audit_log(
            logging.WARNING,
            "public_rsvp_recognized_email_failed",
            request,
            target=AuditTarget(
                type=AuditTargetType.USER, id=str(user.pk), details={"error": str(exc)}
            ),
        )


def _refuse_phone_with_email(request, phone: str) -> None:
    """Email the phone's owner their manage link instead; runs before the RSVP transaction so the token survives the 409."""
    user = User.objects.filter(phone_number=phone).first()
    if user is None or not user.can_use_public_rsvp or not user.email:
        return
    _send_recognized_login_link(request, user)
    raise_validation(Code.Event.RSVP_LINK_EMAILED, status_code=409)


@router.post(
    "/public/events/{event_id}/rsvp-phone-check/",
    response={200: PublicRsvpPhoneCheckOut, 404: ErrorOut, 429: ErrorOut},
    auth=None,
)
@rate_limit(key_func=client_ip, rate="20/h")
@audit_rsvp_failure
def check_public_rsvp_phone(request, event_id, payload: PublicRsvpPhoneCheckIn):
    """Resolve a phone number to member/non-member/new; non-members always get an emailed manage link so the response never reveals whether they attended."""
    load_public_rsvp_event(event_id)  # raises 404/400 if the event isn't open to public rsvp
    try:
        phone = validate_phone(payload.phone_number, PUBLIC_FORM_PHONE_REGION)
    except ValidationException:
        phone = None
    status, user = _classify_public_rsvp_phone(request, phone)
    audit_phone_check(
        request,
        "public_rsvp_phone_checked",
        PhoneCheck(status, payload.phone_number, phone, user),
        event_id=event_id,
    )
    return Status(200, PublicRsvpPhoneCheckOut(status=status))


def _classify_public_rsvp_phone(
    request, phone: str | None
) -> tuple[PublicRsvpPhoneStatus, User | None]:
    if phone is None:
        return PublicRsvpPhoneStatus.NEW, None
    user = User.objects.filter(phone_number=phone).first()
    if user is None:
        return PublicRsvpPhoneStatus.NEW, None
    # Login only reveals a guidelines pause after the right password, archived or not.
    if not user.can_use_public_rsvp:
        return PublicRsvpPhoneStatus.MEMBER, user
    if not user.email:
        # No inbox to send a manage link to, so they fill in the form instead.
        return PublicRsvpPhoneStatus.NEW, user
    _send_recognized_login_link(request, user)
    return PublicRsvpPhoneStatus.NON_MEMBER, user


@router.post(
    "/public/events/{event_id}/rsvp/",
    response={
        200: PublicRsvpOut,
        400: ErrorOut,
        404: ErrorOut,
        409: ErrorOut,
        422: ErrorOut,
        429: ErrorOut,
    },
    auth=None,
)
@rate_limit(key_func=client_ip, rate="5/h")
@audit_rsvp_failure
def submit_public_rsvp(request, event_id, payload: PublicRsvpIn):
    event = load_public_rsvp_event(event_id)

    # Honeypot trip — decoy 200 before validation, so bots get no feedback.
    if payload.website.strip():
        audit_log(
            logging.WARNING,
            "public_rsvp_honeypot_tripped",
            request,
            persist=False,
            target=AuditTarget(type=AuditTargetType.EVENT, id=str(event_id)),
        )
        return Status(200, _public_rsvp_decoy(event, payload.status, False))

    first_name = payload.first_name.strip()
    last_name = payload.last_name.strip()
    validate_display_name(first_name, field="first_name")
    if last_name:
        validate_display_name(last_name, field="last_name")
    validated_phone = validate_phone(payload.phone_number, PUBLIC_FORM_PHONE_REGION)
    normalized_email = payload.email.strip().lower()
    validate_rsvp_status(payload.status)
    reject_if_rejected_applicant(request, validated_phone, event.id)
    _refuse_phone_with_email(request, validated_phone)
    _redirect_email_collision(request, normalized_email, validated_phone)

    with transaction.atomic():
        user, created = _resolve_public_rsvper(
            request=request,
            first_name=first_name,
            last_name=last_name,
            email=normalized_email,
            phone=validated_phone,
        )
        final_status, promoted_user_ids, _previous_status = apply_rsvp_in_transaction(
            event.id,
            user,
            RsvpApply(
                status=payload.status,
                paid_confirmed=payload.paid_confirmed,
                answers=payload.questionnaire_responses,
            ),
        )
        token = PublicRsvpToken.issue_or_extend(user)

    audit_log(
        logging.INFO,
        "public_rsvp_created",
        request,
        target=AuditTarget(
            type=AuditTargetType.EVENT,
            id=str(event.id),
            details={
                "user_id": str(user.pk),
                "status": final_status,
                **payment_audit_details(event.id, user.pk),
            },
        ),
    )

    sent_decline_note = post_rsvp_comment(event.id, user, final_status, payload.comment)

    waitlisted = final_status == RSVPStatus.WAITLISTED
    _send_confirmation_email(request, event, user, token.token, waitlisted)
    email_promoted_users(request, event, promoted_user_ids)

    fresh_event = (
        Event.objects.select_related("created_by")
        .prefetch_related("co_hosts", "invited_users", "rsvps__user")
        .get(id=event.id)
    )
    if not sent_decline_note:
        notify_rsvp_status_changed(fresh_event, user, final_status)
    broadcast_capacity_change(event.id)
    final_rsvp = user.event_rsvps.get(event=fresh_event)
    # A known phone proves nothing about who is submitting, so they get the visitor view and no token.
    returned_token = token.token if created else ""
    return Status(
        200,
        PublicRsvpOut(
            event=event_out(fresh_event, user if created else None),
            rsvp=PublicRsvpStateOut(status=final_rsvp.status, has_plus_one=final_rsvp.has_plus_one),
            rsvp_token=returned_token,
        ),
    )
