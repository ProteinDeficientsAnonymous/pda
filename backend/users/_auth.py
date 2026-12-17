"""Authentication endpoints (login, token refresh, me)."""

import logging
import time

from community.image_compress import AVATAR_MAX_EDGE, UnsafeImageError, commit_photo, stored_photo
from community.validation import Code, raise_validation
from config.audit import AuditTarget, AuditTargetType, audit_log, audit_log_before_raise
from config.auth import gated_jwt
from config.ratelimit import client_ip, rate_limit
from django.contrib.auth import authenticate
from django.http import HttpResponse
from django.utils import timezone
from ninja import File, Router
from ninja.files import UploadedFile
from ninja.responses import Status
from ninja_jwt.exceptions import TokenError
from ninja_jwt.tokens import RefreshToken

from users._consents import ConsentScreenEvent, ConsentType, stamp_consents
from users._login_blocks import reject_blocked_login
from users._onboarding_audit import audit_onboarding_failure
from users._password_validation import validate_password
from users.helpers import (
    check_and_set_email,
    require_first_name,
    resolve_name_fields,
)
from users.models import User
from users.phone import normalize_phone_number
from users.refresh_cookie import (
    clear_refresh_cookie,
    read_refresh_cookie,
    set_refresh_cookie,
)
from users.schemas import (
    AcceptConsentsIn,
    AccessOut,
    BirthdayIn,
    ChangePasswordIn,
    ConsentScreenEventIn,
    ErrorOut,
    LoginIn,
    LogoutOut,
    MePatchIn,
    OnboardingIn,
    TokenOut,
    UserOut,
    VeganniversaryIn,
)

logger = logging.getLogger("pda.auth")

router = Router()

_MAX_PHOTO_SIZE = 5 * 1024 * 1024  # 5 MB
_ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
    "image/heic",
    "image/heif",
}


def _login_failed_details(phone_number: str) -> dict:
    """Name the member whose sign-in failed, by id only, so stuck members can be spotted."""
    phone = normalize_phone_number(phone_number)
    user_id = User.objects.filter(phone_number=phone).values_list("pk", flat=True).first()
    details = {"reason": "invalid_credentials"}
    return {**details, "user_id": str(user_id)} if user_id else details


@router.post(
    "/login/", response={200: TokenOut, 401: ErrorOut, 403: ErrorOut, 429: ErrorOut}, auth=None
)
@rate_limit(key_func=client_ip, rate="5/m")
def login(request, payload: LoginIn, response: HttpResponse):
    auth_user = authenticate(request, username=payload.phone_number, password=payload.password)
    if auth_user is None:
        logger.warning("Authentication failure: invalid credentials")
        audit_log_before_raise(
            logging.WARNING,
            "login_failed",
            request,
            target=AuditTarget(details=_login_failed_details(payload.phone_number)),
        )
        raise_validation(Code.Auth.INVALID_CREDENTIALS, status_code=401)
    user = User.objects.get(pk=auth_user.pk)
    reject_blocked_login(request, user, "login")
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])
    refresh = RefreshToken.for_user(user)
    request.auth = user
    set_refresh_cookie(response, str(refresh))
    audit_log(
        logging.INFO,
        "login_success",
        request,
        target=AuditTarget(type=AuditTargetType.USER, id=str(user.pk)),
    )
    return Status(200, TokenOut(access=str(getattr(refresh, "access_token"))))


@router.post("/refresh/", response={200: AccessOut, 401: ErrorOut}, auth=None)
def refresh_token(request, response: HttpResponse):
    token = read_refresh_cookie(request)
    if not token:
        raise_validation(Code.Auth.REFRESH_TOKEN_INVALID, status_code=401)
    try:
        old_refresh = RefreshToken(token)
        # Mint fresh, don't reuse old_refresh — it keeps the original exp.
        user = User.objects.get(pk=old_refresh.payload["user_id"])
        refresh = RefreshToken.for_user(user)
        set_refresh_cookie(response, str(refresh))
        return Status(200, AccessOut(access=str(refresh.access_token)))
    except (TokenError, User.DoesNotExist):
        raise_validation(
            Code.Auth.REFRESH_TOKEN_INVALID, status_code=401, clear_refresh_cookie=True
        )
    except Exception:
        logger.exception("Unexpected error during token refresh")
        raise_validation(Code.Auth.REFRESH_FAILED, status_code=401, clear_refresh_cookie=True)


@router.post("/logout/", response={200: LogoutOut}, auth=None)
def logout(request, response: HttpResponse):
    """Clear the refresh cookie. Idempotent; safe to call unauthenticated."""
    clear_refresh_cookie(response)
    return Status(200, LogoutOut(detail="logged out"))


@router.get("/me/", response={200: UserOut, 401: ErrorOut, 403: ErrorOut}, auth=gated_jwt)
def me(request):
    user = request.auth
    if user.is_guidelines_paused:
        raise_validation(Code.Auth.ACCOUNT_GUIDELINES_PAUSED, status_code=403)
    return Status(200, UserOut.for_self(user))


# Fields copied straight from payload to user with no extra validation.
_ME_PATCH_PASSTHROUGH_FIELDS = (
    "needs_onboarding",
    "show_phone",
    "show_email",
    "show_birthday",
    "show_veganniversary",
    "veganniversary_shoutout_opt_in",
    "has_seen_veganniversary",
    "hide_last_name",
    "weekly_digest_opt_out",
    "monthly_digest_opt_out",
    "whatsapp_reminder_opt_out",
    "attendance_nudge_opt_out",
    "host_digest_opt_out",
    "week_start",
    "calendar_feed_scope",
    "calendar_feed_excluded_types",
)
# Passthrough fields that also get whitespace-stripped.
_ME_PATCH_STRIPPED_FIELDS = ("bio", "pronouns", "nickname")


def _apply_birthday(user, birthday: BirthdayIn | None) -> None:
    user.birthday_month = birthday.month if birthday else None
    user.birthday_day = birthday.day if birthday else None
    user.birthday_year = birthday.year if birthday else None


def _apply_veganniversary(user, veganniversary: VeganniversaryIn | None) -> None:
    user.veganniversary_month = veganniversary.month if veganniversary else None
    user.veganniversary_day = veganniversary.day if veganniversary else None
    user.veganniversary_year = veganniversary.year if veganniversary else None


_ME_PATCH_COLUMN_GROUPS = {
    "birthday": ("birthday_month", "birthday_day", "birthday_year"),
    "veganniversary": ("veganniversary_month", "veganniversary_day", "veganniversary_year"),
}


def save_me_patch(user, changed: list[str]) -> None:
    """Write only the patched columns so a second in-flight save cannot restore them."""
    fields: list[str] = []
    for name in changed:
        fields.extend(_ME_PATCH_COLUMN_GROUPS.get(name, (name,)))
    if fields:
        user.save(update_fields=fields)


def apply_me_patch(user, payload: MePatchIn) -> list[str]:
    """Apply MePatchIn fields to user. Returns the list of changed fields.

    Raises ValidationException on invalid input — caller lets it propagate
    to the global handler.
    """
    changed: list[str] = []
    if resolve_name_fields(user, payload):
        changed.extend(["first_name", "last_name"])
    if payload.email is not None:
        check_and_set_email(user, payload.email, exclude_pk=user.pk)
        changed.append("email")
    for attr in _ME_PATCH_STRIPPED_FIELDS:
        value = getattr(payload, attr)
        if value is not None:
            setattr(user, attr, value.strip())
            changed.append(attr)
    for attr in _ME_PATCH_PASSTHROUGH_FIELDS:
        value = getattr(payload, attr)
        if value is not None:
            setattr(user, attr, value)
            changed.append(attr)
    # birthday is nullable: a sent-but-null value is an explicit clear, so key on
    # whether the field was present in the payload rather than on it being None.
    if "birthday" in payload.model_fields_set:
        _apply_birthday(user, payload.birthday)
        changed.append("birthday")
    if "veganniversary" in payload.model_fields_set:
        _apply_veganniversary(user, payload.veganniversary)
        changed.append("veganniversary")
    return changed


@router.patch("/me/", response={200: UserOut, 400: ErrorOut, 409: ErrorOut}, auth=gated_jwt)
def update_me(request, payload: MePatchIn):
    user = request.auth
    changed = apply_me_patch(user, payload)
    # Setting either contact toggle means they've made the privacy choice the consent gate asks for.
    stamped: list[str] = []
    if payload.show_phone is not None or payload.show_email is not None:
        stamped = stamp_consents(user, [ConsentType.CONTACT_PRIVACY])
        changed.extend(stamped)
    save_me_patch(user, changed)
    if stamped:
        audit_log(
            logging.INFO,
            "consents_accepted",
            request,
            target=AuditTarget(
                type=AuditTargetType.USER,
                id=str(user.pk),
                details={"consent_types": [str(ConsentType.CONTACT_PRIVACY)]},
            ),
        )
    user = User.objects.prefetch_related("roles").get(pk=user.pk)
    if changed:
        audit_log(
            logging.INFO,
            "profile_updated",
            request,
            target=AuditTarget(
                type=AuditTargetType.USER, id=str(user.pk), details={"fields_changed": changed}
            ),
        )
    return Status(200, UserOut.for_self(user))


@router.post("/me/photo/", response={200: UserOut, 400: ErrorOut, 429: ErrorOut}, auth=gated_jwt)
@rate_limit(key_func=lambda r: str(r.auth.pk), rate="20/h")
def upload_photo(request, photo: UploadedFile = File(...)):  # ty: ignore[call-non-callable]
    if photo.content_type not in _ALLOWED_IMAGE_TYPES:
        raise_validation(
            Code.Photo.TYPE_NOT_ALLOWED,
            field="photo",
            status_code=400,
            allowed=sorted(_ALLOWED_IMAGE_TYPES),
        )
    if photo.size and photo.size > _MAX_PHOTO_SIZE:
        raise_validation(
            Code.Photo.TOO_LARGE,
            field="photo",
            status_code=400,
            max_mb=_MAX_PHOTO_SIZE // (1024 * 1024),
        )
    user = request.auth
    try:
        body, ext = stored_photo(photo.read(), photo.name or "", AVATAR_MAX_EDGE)
    except UnsafeImageError:
        raise_validation(Code.Photo.UNSAFE, field="photo", status_code=400)
    commit_photo(user, "profile_photo", f"{user.pk}_{int(time.time())}.{ext}", body)
    audit_log(
        logging.INFO,
        "profile_photo_uploaded",
        request,
        target=AuditTarget(type=AuditTargetType.USER, id=str(user.pk)),
    )
    return Status(200, UserOut.for_self(user))


@router.delete("/me/photo/", response={200: UserOut}, auth=gated_jwt)
def delete_photo(request):
    user = request.auth
    if user.profile_photo:
        user.profile_photo.delete(save=False)
        user.profile_photo = ""
        user.photo_updated_at = None
        user.save(update_fields=["profile_photo", "photo_updated_at"])
    audit_log(
        logging.INFO,
        "profile_photo_deleted",
        request,
        target=AuditTarget(type=AuditTargetType.USER, id=str(user.pk)),
    )
    return Status(200, UserOut.for_self(user))


@router.post(
    "/complete-onboarding/",
    response={200: UserOut, 400: ErrorOut, 409: ErrorOut, 422: ErrorOut},
    auth=gated_jwt,
)
@audit_onboarding_failure
def complete_onboarding(request, payload: OnboardingIn):
    pw_errors = validate_password(payload.new_password)
    if pw_errors:
        raise_validation(
            Code.Password.INVALID, field="new_password", status_code=400, reasons=pw_errors
        )
    user = request.auth
    # Reject reusing the current password. Only meaningful when the user still
    # has a usable one — a forced-reset user has an unusable password, so
    # check_password always fails and this is correctly skipped.
    if user.has_usable_password() and user.check_password(payload.new_password):
        raise_validation(Code.Password.SAME_AS_OLD, field="new_password", status_code=400)
    resolve_name_fields(user, payload)
    # Bulk/phone-only accounts reach onboarding with no name; a name-less
    # payload must not let them complete with an empty first_name (Issue 733).
    require_first_name(user)
    if payload.email is not None:
        check_and_set_email(user, payload.email, exclude_pk=user.pk)
    elif not user.email:
        raise_validation(Code.Email.REQUIRED, field="email", status_code=422)
    if payload.pronouns is not None:
        user.pronouns = payload.pronouns.strip()
    user.set_password(payload.new_password)
    if user.needs_onboarding and user.onboarded_at is None:
        user.onboarded_at = timezone.now()
    user.needs_onboarding = False
    user.needs_password_reset = False
    # The onboarding profile step already shows the privacy toggles.
    stamp_consents(user, [*payload.consent_types, ConsentType.CONTACT_PRIVACY])
    user.save()
    audit_log(
        logging.INFO,
        "onboarding_completed",
        request,
        target=AuditTarget(type=AuditTargetType.USER, id=str(user.pk)),
    )
    return Status(200, UserOut.for_self(user))


@router.post("/accept-consents/", response={200: UserOut}, auth=gated_jwt)
@rate_limit(key_func=lambda r: str(r.auth.pk), rate="10/m")
def accept_consents(request, payload: AcceptConsentsIn):
    """Record the consents the caller is accepting, clearing the relevant gates."""
    user = request.auth
    changed = stamp_consents(user, payload.consent_types)
    if changed:
        user.save(update_fields=changed)
    audit_log(
        logging.INFO,
        "consents_accepted",
        request,
        target=AuditTarget(
            type=AuditTargetType.USER,
            id=str(user.pk),
            details={"consent_types": [str(c) for c in payload.consent_types]},
        ),
    )
    return Status(200, UserOut.for_self(user))


@router.post("/consent-events/", response={204: None}, auth=gated_jwt)
@rate_limit(key_func=lambda r: str(r.auth.pk), rate="30/h")
def record_consent_screen_event(request, payload: ConsentScreenEventIn):
    """Audit that the consent screen was viewed or declined, with the consents it was asking for."""
    user = request.auth
    action = {
        ConsentScreenEvent.VIEWED: "consent_screen_viewed",
        ConsentScreenEvent.DECLINED: "consent_screen_declined",
    }[payload.event]
    audit_log(
        logging.INFO,
        action,
        request,
        target=AuditTarget(
            type=AuditTargetType.USER,
            id=str(user.pk),
            details={"consent_types": [str(c) for c in payload.consent_types]},
        ),
    )
    return Status(204, None)


@router.post("/change-password/", response={200: ErrorOut, 400: ErrorOut}, auth=gated_jwt)
def change_password(request, payload: ChangePasswordIn):
    user = request.auth
    if not user.check_password(payload.current_password):
        audit_log_before_raise(
            logging.WARNING,
            "password_change_failed",
            request,
            target=AuditTarget(
                type=AuditTargetType.USER,
                id=str(user.pk),
                details={"reason": "wrong_current_password"},
            ),
        )
        raise_validation(
            Code.Auth.CURRENT_PASSWORD_INCORRECT, field="current_password", status_code=400
        )
    pw_errors = validate_password(payload.new_password)
    if pw_errors:
        raise_validation(
            Code.Password.INVALID, field="new_password", status_code=400, reasons=pw_errors
        )
    # current_password was just verified correct, so a matching new password is a
    # no-op reuse — reject it.
    if user.check_password(payload.new_password):
        raise_validation(Code.Password.SAME_AS_OLD, field="new_password", status_code=400)
    user.set_password(payload.new_password)
    # Setting a password also satisfies a pending forced reset.
    user.needs_password_reset = False
    user.save()
    audit_log(
        logging.INFO,
        "password_changed",
        request,
        target=AuditTarget(type=AuditTargetType.USER, id=str(user.pk)),
    )
    return Status(200, ErrorOut(detail="Password updated successfully."))
