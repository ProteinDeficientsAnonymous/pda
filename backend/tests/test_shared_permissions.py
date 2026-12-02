import logging
from types import SimpleNamespace

import pytest
from community.shared import require_permission
from community.validation import Code, ValidationException
from config.audit import AuditTarget, AuditTargetType
from users.permissions import PermissionKey


def _request(*permissions: PermissionKey):
    from tests._users import make_user

    return SimpleNamespace(auth=make_user(*permissions), META={}, headers={})


@pytest.mark.django_db
class TestRequirePermission:
    def test_passes_with_key(self):
        request = _request(PermissionKey.MANAGE_USERS)
        require_permission(request, PermissionKey.MANAGE_USERS, endpoint="x")

    def test_denies_without_key(self):
        with pytest.raises(ValidationException) as exc:
            require_permission(_request(), PermissionKey.MANAGE_USERS, endpoint="list_users")
        assert exc.value.status_code == 403
        assert exc.value.code == Code.Perm.DENIED
        assert exc.value.params == {"action": "list_users"}

    def test_passes_when_any_key_matches(self):
        request = _request(PermissionKey.MANAGE_SURVEYS)
        require_permission(
            request, PermissionKey.MANAGE_USERS, PermissionKey.MANAGE_SURVEYS, endpoint="x"
        )

    def test_audit_details_include_endpoint(self):
        records: list[logging.LogRecord] = []

        class _Capture(logging.Handler):
            def emit(self, record):
                records.append(record)

        audit_logger = logging.getLogger("pda.audit")
        handler = _Capture()
        audit_logger.addHandler(handler)
        try:
            with pytest.raises(ValidationException) as exc:
                require_permission(
                    _request(),
                    PermissionKey.MANAGE_USERS,
                    PermissionKey.MANAGE_SURVEYS,
                    endpoint="list_users",
                    action="manage_users",
                    target=AuditTarget(AuditTargetType.USER, "u1", {"extra": 1}),
                )
        finally:
            audit_logger.removeHandler(handler)

        assert exc.value.params == {"action": "manage_users"}
        match = next(r for r in records if getattr(r, "action", None) == "permission_denied")
        assert match.target_type == AuditTargetType.USER
        assert match.target_id == "u1"
        assert match.details["endpoint"] == "list_users"
        assert match.details["required_permission"] == ["manage_users", "manage_surveys"]
        assert match.details["extra"] == 1
