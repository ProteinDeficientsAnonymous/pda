import logging
import re
from collections.abc import Callable
from datetime import date, datetime, time
from urllib.parse import urlparse

from config.audit import AuditTarget, AuditTargetType, audit_log
from config.auth import HARD_ACCOUNT_BLOCKS, account_block_code
from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.http import HttpRequest, HttpResponse
from django.utils import timezone
from ninja.security import HttpBearer
from ninja_jwt.authentication import JWTBaseAuthentication
from ninja_jwt.exceptions import AuthenticationFailed, TokenError
from pydantic import BaseModel
from users.models import User as UserModel
from users.permissions import PermissionKey

from community.validation import Code, ValidationException, raise_validation

logger = logging.getLogger("pda.community")


# Reads stay public. Pause and archive 403 on every write. A pending account
# (password, onboarding, consent) is anonymous on writes that already allow
# anonymous callers, and 403 on every other write.
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def _allows_anonymous_write(path: str) -> bool:
    return path == "/api/community/feedback/" or (
        path.startswith("/api/community/surveys/view/") and path.endswith("/respond/")
    )


class OptionalJWTAuth(JWTBaseAuthentication, HttpBearer):
    """Anonymous for a missing or blocked token on reads; 401 for an expired or invalid one.

    Pause and archive 403 on writes. Pending accounts are anonymous on writes
    that already allow anonymous callers, and 403 on every other write.
    """

    def authenticate(self, request: HttpRequest, token: str):
        user = self._user_from_token(request, token)
        if not isinstance(user, UserModel):
            return user
        code = account_block_code(user)
        if code is None:
            return user
        if request.method in _SAFE_METHODS or (
            code not in HARD_ACCOUNT_BLOCKS and _allows_anonymous_write(request.path)
        ):
            request.user = AnonymousUser()
            return AnonymousUser()
        raise ValidationException(code, status_code=403)

    def _user_from_token(self, request: HttpRequest, token: str):
        try:
            return self.jwt_authenticate(request, token)
        except (AuthenticationFailed, TokenError):
            # 401 so the client refreshes and retries; anonymous would hide drafts from their host.
            raise
        except Exception:
            # Anything else (DB error, misconfiguration) is unexpected: log it
            # so it stays observable, but still degrade to anonymous rather
            # than 500 a public endpoint.
            logger.warning("optional jwt auth: unexpected error", exc_info=True)
            return AnonymousUser()

    def __call__(self, request: HttpRequest):
        result = super().__call__(request)
        # No Authorization header → super().__call__ returns None
        if result is None:
            return AnonymousUser()
        return result


optional_jwt = OptionalJWTAuth()


class ErrorOut(BaseModel):
    detail: str


_DISPLAY_NAME_REJECT_RE = re.compile(r'[\d@#$%^&*()+=\[\]{}<>|\\/:;!?~`"]')


_DISPLAY_NAME_MAX_LENGTH = 64


def require_permission(  # noqa: PLR0913
    request,
    *keys: PermissionKey,
    endpoint: str,
    action: str | None = None,
    target_type: AuditTargetType | str = "",
    target_id: str = "",
    details: dict | None = None,
) -> None:
    """Raise 403 and write a permission_denied audit unless the caller holds any of keys.

    request(HttpRequest): the authenticated request.
    keys(PermissionKey): permissions that each grant access.
    endpoint(str): operation name recorded in the audit entry.
    action(str | None): action param on the error; defaults to endpoint.
    target_type(AuditTargetType | str): audit target type.
    target_id(str): audit target id.
    details(dict | None): extra audit details.
    """
    if any(request.auth.has_permission(key) for key in keys):
        return
    audit_log(
        logging.WARNING,
        "permission_denied",
        request,
        persist=False,
        target=AuditTarget(
            type=target_type,
            id=target_id,
            details={
                "endpoint": endpoint,
                "required_permission": keys[0] if len(keys) == 1 else list(keys),
                **(details or {}),
            },
        ),
    )
    raise_validation(Code.Perm.DENIED, status_code=403, action=action or endpoint)


def validate_display_name(name: str, field: str = "display_name") -> None:
    """Raise ValidationException if the display name is invalid.

    Allows Unicode letters, combining marks, apostrophes, hyphens, spaces, and periods.
    Rejects digits, email/URL characters, and names that contain no letters.
    """
    stripped = name.strip()
    if not stripped:
        raise_validation(Code.DisplayName.REQUIRED, field=field)
    if len(stripped) > _DISPLAY_NAME_MAX_LENGTH:
        raise_validation(
            Code.DisplayName.TOO_LONG, field=field, max_length=_DISPLAY_NAME_MAX_LENGTH
        )
    if _DISPLAY_NAME_REJECT_RE.search(stripped):
        raise_validation(Code.DisplayName.INVALID_CHARS, field=field)
    if all(c in " '-." for c in stripped):
        raise_validation(Code.DisplayName.NEEDS_A_LETTER, field=field)


def local_midnight(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=settings.COMMUNITY_TZ)


def csv_safe(value: str) -> str:
    # Prefix a leading apostrophe so spreadsheet apps don't execute
    # user-controlled text as formulas (CSV injection).
    if value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def csv_response(body: str, filename: str) -> HttpResponse:
    # The BOM makes Excel decode as utf-8 instead of the system codepage.
    response = HttpResponse("\ufeff" + body, content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def render_template_placeholders(body: str, placeholders: dict[str, str]) -> str:
    """Substitute ``${NAME}``-style placeholders in an admin-editable template body."""
    for name, value in placeholders.items():
        body = body.replace(f"${{{name}}}", value)
    return body


_WHATSAPP_KNOWN_HOSTS = {"chat.whatsapp.com", "wa.me", "whats.app"}


def _normalize_url(url: str) -> str:
    return url if url.startswith(("http://", "https://")) else f"https://{url}"


def _strip_www(host: str) -> str:
    return host.removeprefix("www.")


def require_url_path(url: str, field: str) -> str:
    """Validate that a URL has a non-trivial path (not bare domain)."""
    if not url:
        return url
    normalized = _normalize_url(url)
    try:
        parsed = urlparse(normalized)
    except ValueError:
        raise_validation(Code.Url.INVALID, field=field)
    if not parsed.netloc:
        raise_validation(Code.Url.INVALID, field=field)
    path = parsed.path.rstrip("/")
    if not path:
        raise_validation(Code.Url.PATH_REQUIRED, field=field)
    return normalized


def validate_whatsapp_url(url: str, field: str) -> str:
    if not url:
        return url
    try:
        parsed = urlparse(_normalize_url(url))
    except ValueError:
        raise_validation(Code.Url.INVALID, field=field)
    host = _strip_www(parsed.netloc.lower())
    if host not in _WHATSAPP_KNOWN_HOSTS:
        raise_validation(
            Code.Url.WHATSAPP_NOT_RECOGNIZED,
            field=field,
            allowed_hosts=sorted(_WHATSAPP_KNOWN_HOSTS),
        )
    return require_url_path(url, field=field)


def flatten_to_single_line(value: str) -> str:
    r"""Collapse every line-break in untrusted text into a single space.

    splitlines() covers \n \r \r\n \v \f \x1c-\x1e \x85    , so this
    neutralizes any sink where a newline in user input would let the value
    inject extra structure — an email header line, a GitHub issue title, etc.
    """
    return " ".join(value.splitlines()).strip()


def authenticated_user(requesting_user) -> "UserModel | None":
    """Return the user if authenticated, None if anonymous."""
    if requesting_user is None or isinstance(requesting_user, AnonymousUser):
        return None
    return requesting_user


def gated(value, default, visible: bool):
    """Return value if visible, default otherwise."""
    return value if visible else default


def day_only(dt: datetime) -> datetime:
    return timezone.localtime(dt, settings.COMMUNITY_TZ).replace(
        hour=0, minute=0, second=0, microsecond=0
    )


def sort_by_day_then_id[T](rows: list[T], key: Callable[[T], datetime]) -> list[T]:
    """Sort newest community day first, ties by id, so exact time never orders anonymous rows."""
    rows.sort(key=lambda r: str(r.id))  # ty: ignore[unresolved-attribute]
    rows.sort(key=lambda r: day_only(key(r)), reverse=True)
    return rows
