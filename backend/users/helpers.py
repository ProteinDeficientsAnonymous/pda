"""User creation and validation helpers."""

import secrets
import string
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from community.shared import validate_display_name
from community.validation import Code, raise_validation
from django.conf import settings
from django.db.models import prefetch_related_objects
from django.utils import timezone

from users.email_utils import normalize_email
from users.models import (
    MagicLoginToken,
    MagicLoginTokenSource,
    MembershipStatus,
    PublicRsvpToken,
    User,
    status_change_stamp,
)
from users.phone import ADMIN_ENTERED_PHONE_REGION, validate_phone
from users.roles import Role


@dataclass(frozen=True)
class NewMemberFields:
    """Identity + role for ``create_user_with_role``."""

    phone: str
    first_name: str
    last_name: str
    email: str | None
    role_id: str | None = None


@dataclass
class ConsentTimestamps:
    """Consent timestamps captured on a JoinRequest before user creation."""

    guidelines_consent_at: datetime | None = None
    sms_consent_at: datetime | None = None


def _generate_temp_password(length: int = 16) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


class NamePatchPayload(Protocol):
    first_name: str | None
    last_name: str | None


def require_first_name(user: User) -> None:
    """Raise REQUIRED if user.first_name is empty after a name patch (Issue 733)."""
    if not user.first_name.strip():
        raise_validation(Code.DisplayName.REQUIRED, field="first_name")


def _apply_split_names(user: User, payload: NamePatchPayload) -> None:
    """Apply provided first/last name fields to user (in memory)."""
    if payload.first_name is not None:
        validate_display_name(payload.first_name, field="first_name")
        user.first_name = payload.first_name.strip()
    if payload.last_name is not None:
        if payload.last_name.strip():
            validate_display_name(payload.last_name, field="last_name")
        user.last_name = payload.last_name.strip()


def resolve_name_fields(user: User, payload: NamePatchPayload) -> bool:
    """Apply first/last name from a patch payload to user (in memory).

    Returns True if any name field was set. Raises REQUIRED when the resulting
    first_name would be empty — a last-name-only patch may not clear (or leave
    empty) the required first name.
    """
    if payload.first_name is None and payload.last_name is None:
        return False
    _apply_split_names(user, payload)
    require_first_name(user)
    return True


def create_magic_token(
    user: User,
    *,
    requires_password_reset: bool = False,
    source: str = MagicLoginTokenSource.ADMIN,
) -> str:
    """Create a one-time magic login token. Returns the token UUID string.

    Pass requires_password_reset=True for self-service login links so consuming
    the token forces a password reset (admin onboarding links leave it False).
    Pass source=SELF_SERVICE only for the user's own login-link request — that is
    the only source the self-service cooldown counts.
    """
    magic = MagicLoginToken.create_for_user(
        user, requires_password_reset=requires_password_reset, source=source
    )
    return str(magic.token)


def magic_login_url(token: str) -> str:
    return f"{settings.FRONTEND_BASE_URL}/magic-login/{token}"


def is_last_admin(user: User) -> bool:
    try:
        admin_role = Role.objects.get(name="admin", is_default=True)
    except Role.DoesNotExist:
        return False
    if not user.roles.filter(pk=admin_role.pk).exists():
        return False
    return admin_role.users.filter(archived_at__isnull=True).count() <= 1


def is_admin(user: User) -> bool:
    """True if the user holds the built-in admin role; prefetches roles once so name lists don't query per row."""
    if "roles" not in getattr(user, "_prefetched_objects_cache", {}):
        prefetch_related_objects([user], "roles")
    return any(r.name == "admin" and r.is_default for r in user.roles.all())


def pause_refusal(user: User, requester: User) -> str | None:
    """Error code refusing any pause of this user by the requester, or None if it is allowed."""
    if user.pk == requester.pk:
        return Code.User.CANNOT_PAUSE_SELF
    if is_admin(user):
        return Code.User.CANNOT_PAUSE_ADMIN
    return None


def _sees_full_name(target: User, viewer: User | None) -> bool:
    """Unarchived admins and the target themself always see the full name; None viewer is anonymous."""
    if viewer is None:
        return False
    return target.id == viewer.id or (not viewer.is_archived and is_admin(viewer))


def visible_name(target: User, viewer: User | None) -> tuple[str, str]:
    """(last_name, full_name) as viewer should see them; see _sees_full_name."""
    if target.hide_last_name and not _sees_full_name(target, viewer):
        return "", target.first_name.strip()
    return target.last_name, target.full_name


def visible_display_name(target: User, viewer: User | None) -> str:
    """Member-facing name honoring hide_last_name, falling back to phone.

    viewer=None (anonymous/optional-auth) is treated as non-admin, non-self.
    When the last name is hidden we can only show first_name — full_name would
    leak the last name. The phone fallback is suppressed when show_phone is
    false so a nameless member's private number is never surfaced as their name.
    """
    if target.hide_last_name and not _sees_full_name(target, viewer):
        name = target.first_name.strip()
    else:
        name = target.full_name
    return _name_or_fallback(target, name)


def full_display_name(target: User) -> str:
    """Display name that ignores hide_last_name; callers must check the viewer may see it."""
    return _name_or_fallback(target, target.full_name)


def _name_or_fallback(target: User, name: str) -> str:
    if name:
        return name
    return target.phone_number if target.show_phone else "member"


def check_and_set_email(
    user: User,
    raw: str | None,
    *,
    exclude_pk: uuid.UUID | str | None = None,
) -> None:
    """Normalize email, enforce uniqueness, and assign to user.email.

    Raises ValidationException(409, "email.already_exists") on collision.
    Passes the normalized value (possibly None) through to ``user.email``.

    Pass ``exclude_pk`` for the self-update case so users can re-submit
    their own current email without a false collision.
    """
    normalized = normalize_email(raw)
    if normalized:
        qs = User.objects.filter(email=normalized)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        if qs.exists():
            raise_validation(Code.Email.ALREADY_EXISTS, field="email", status_code=409)
    user.email = normalized


def _guard_admin_role_grant(role_id: str | None, requesting_user: User) -> None:
    """Block assigning the built-in admin role unless the requester is an admin.

    Prevents privilege escalation when a user holds APPROVE_JOIN_REQUESTS but is not
    themselves an admin. No-op for any non-admin role (or no role).
    """
    if not role_id:
        return
    admin_role = Role.objects.filter(name="admin", is_default=True).first()
    if admin_role and str(role_id) == str(admin_role.pk) and not is_admin(requesting_user):
        raise_validation(Code.Role.CANNOT_GRANT_ADMIN, field="role_id", status_code=403)


def create_user_with_role(
    fields: NewMemberFields,
    *,
    requesting_user: User,
    consent: ConsentTimestamps | None = None,
) -> tuple[User, str]:
    """Validate phone, create user, assign role. Returns (user, magic_link_token).

    Raises ValidationException on validation failure (bad phone, duplicate, bad role).
    Assigning the built-in admin role is only permitted when ``requesting_user``
    is themselves an admin (prevents escalation under APPROVE_JOIN_REQUESTS alone).

    Pass ``consent`` when the user was created from a join request that already
    captured consent — otherwise it defaults to None (e.g. admin-created users
    who have no prior consent record).
    """
    validated_phone = validate_phone(fields.phone, ADMIN_ENTERED_PHONE_REGION)
    if User.objects.filter(phone_number=validated_phone).exists():
        raise_validation(Code.Phone.ALREADY_EXISTS, field="phone_number", status_code=409)
    normalized_email = normalize_email(fields.email)
    if normalized_email and User.objects.filter(email=normalized_email).exists():
        raise_validation(Code.Email.ALREADY_EXISTS, field="email", status_code=409)
    _guard_admin_role_grant(fields.role_id, requesting_user)
    user = User.objects.create_user(
        phone_number=validated_phone,
        first_name=fields.first_name,
        last_name=fields.last_name,
        email=normalized_email,
        membership_status=MembershipStatus.ACTIVE_MEMBER,
        **status_change_stamp(requesting_user),
        needs_onboarding=True,
        guidelines_consent_at=consent.guidelines_consent_at if consent else None,
        sms_consent_at=consent.sms_consent_at if consent else None,
    )
    user.set_unusable_password()
    user.save(update_fields=["password"])
    try:
        if fields.role_id:
            role = Role.objects.get(pk=fields.role_id)
            user.roles.add(role)
        else:
            member_role = Role.objects.filter(name="member", is_default=True).first()
            if member_role:
                user.roles.add(member_role)
    except Role.DoesNotExist:
        user.delete()
        raise_validation(Code.Role.NOT_FOUND, field="role_id", status_code=404)
    magic_token = create_magic_token(user)
    return user, magic_token


def validate_admin_role_change(user: User, requesting_user: User, new_roles: list[Role]) -> None:
    """Raise ValidationException if an admin role change is invalid.

    Guards both directions:
    - Removing admin from oneself or the last admin is blocked.
    - Granting the built-in admin role is blocked unless the requester is
      themselves an admin (prevents privilege escalation via MANAGE_USERS).
    """
    admin_role = Role.objects.filter(name="admin", is_default=True).first()
    if not admin_role:
        return

    is_self = str(user.pk) == str(requesting_user.pk)
    is_current_admin = user.roles.filter(pk=admin_role.pk).exists()
    removing_admin = admin_role not in new_roles
    adding_admin = admin_role in new_roles and not is_current_admin

    if adding_admin and not is_admin(requesting_user):
        raise_validation(Code.Role.CANNOT_GRANT_ADMIN, status_code=403)

    if is_self and is_current_admin and removing_admin:
        raise_validation(Code.Role.CANNOT_REMOVE_OWN_ADMIN, status_code=400)

    if is_last_admin(user) and removing_admin:
        raise_validation(Code.Role.CANNOT_REMOVE_LAST_ADMIN, status_code=400)


def validate_member_role_required(new_roles: list[Role]) -> None:
    """Raise ValidationException if the new role set is missing the built-in member role."""
    member_role = Role.objects.filter(name="member", is_default=True).first()
    if not member_role:
        return
    if member_role not in new_roles:
        raise_validation(Code.Role.MEMBER_ROLE_REQUIRED, status_code=400)


def elevated_roles(user: User):
    return user.roles.exclude(name="member", is_default=True)


def strip_elevated_roles(user: User) -> list[str]:
    """Remove every role from user except the built-in member role.

    Called on the pause transition so a paused member holds no elevated role.
    Returns the ids of the removed roles (for audit logging).
    """
    removed = list(elevated_roles(user))
    if not removed:
        return []
    user.roles.remove(*removed)
    return [str(r.id) for r in removed]


def grant_membership(user: User) -> None:
    """Add the default member role and revoke any scoped rsvp tokens."""
    member_role = Role.objects.filter(name="member", is_default=True).first()
    if member_role:
        user.roles.add(member_role)
    revoke_public_rsvp_tokens(user)


def revoke_public_rsvp_tokens(user: User) -> None:
    """Kill the user's live /my-rsvps links once they can sign in instead."""
    PublicRsvpToken.objects.filter(user=user, revoked_at__isnull=True).update(
        revoked_at=timezone.now()
    )


def has_profile(user: User) -> bool:
    """True when members can open this user's profile; mirrors the filter in get_member_profile."""
    return (
        user.membership_status == MembershipStatus.ACTIVE_MEMBER
        and user.is_active
        and not user.is_archived
        and not user.needs_onboarding
    )
