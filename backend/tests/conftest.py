import os
from unittest.mock import MagicMock

import pytest
from community.models import EventType, JoinFormQuestion, JoinRequest, PlanningYear, Survey
from django.conf import settings as django_settings
from django.core.cache import caches
from django.db import DatabaseError, connections
from django.test import Client
from django.utils import timezone
from notifications import email_sender as email_sender_module
from notifications.email_sender import SendResult
from users.models import MembershipStatus, User, UserManager
from users.permissions import PermissionKey
from users.roles import Role

from tests._auth import auth_headers_for
from tests._users import make_user


def pytest_configure() -> None:
    # Fast MD5 hasher for tests only — default PBKDF2 is ~600k iterations per create_user.
    django_settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


if _MUTATION_DB_TEMPLATE := os.environ.get("PDA_MUTATION_DB_TEMPLATE"):
    # mutmut runs one pytest session per mutant, in parallel: clone a pre-migrated DB per process
    @pytest.fixture(scope="session")
    def django_db_modify_db_settings() -> None:
        for db in django_settings.DATABASES.values():
            db["TEST"] = {
                **db.get("TEST", {}),
                "NAME": f"{_MUTATION_DB_TEMPLATE}_{os.getpid()}",
                "TEMPLATE": _MUTATION_DB_TEMPLATE,
            }


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_teardown(item, nextitem):
    # transaction=True tests flush the whole DB in teardown — restore the seed-migration rows so later tests and --reuse-db runs see post-migration state.
    yield
    # After the last test the test DB is already dropped, so this would write to the configured DB.
    if nextitem is None and not item.config.getoption("reuse_db"):
        return
    marker = item.get_closest_marker("django_db")
    if marker is not None and marker.kwargs.get("transaction"):
        # Skipped tests never get the fixture, so blocker is missing.
        blocker = item.funcargs.get("django_db_blocker")
        if blocker is not None:
            _restore_seed_rows(blocker)


def _restore_seed_rows(blocker) -> None:
    with blocker.unblock():
        for conn in connections.all():
            contents = getattr(conn, "_test_serialized_contents", None)
            if contents:
                conn.creation.deserialize_db_from_string(contents)


def _default_status(fields: dict) -> MembershipStatus:
    """A member, unless the test's own pause or archive fields say otherwise."""
    if fields.get("archived_at") is not None:
        return MembershipStatus.ARCHIVED
    if fields.get("attendance_paused_at") is not None:
        return MembershipStatus.ATTENDANCE_PAUSED
    return MembershipStatus.ACTIVE_MEMBER


@pytest.fixture(autouse=True)
def use_plain_staticfiles(settings):
    settings.STORAGES = {
        **settings.STORAGES,
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }


@pytest.fixture
def api_client():
    return Client()


@pytest.fixture
def reload_settings(monkeypatch):
    import importlib

    import config.settings as settings_module

    yield lambda: importlib.reload(settings_module)
    monkeypatch.undo()
    importlib.reload(settings_module)


@pytest.fixture
def why_join_id(db):
    q = JoinFormQuestion.objects.filter(required=True).first()
    return str(q.id) if q else ""


def _clear_ratelimit_cache_quietly() -> None:
    # Shares the test's DB connection; swallow errors from an unrolled-back transaction.
    try:
        caches["ratelimit"].clear()
    except DatabaseError:
        pass


@pytest.fixture(autouse=True)
def _clear_rate_limit_cache(request):
    # DB-backed cache: skip it for tests with no DB access (no @pytest.mark.django_db).
    if request.node.get_closest_marker("django_db") is None:
        yield
        return
    _clear_ratelimit_cache_quietly()
    yield
    _clear_ratelimit_cache_quietly()


@pytest.fixture(autouse=True)
def _default_test_users_consented(monkeypatch):
    """Make test-created users count as already-consented to the guidelines.

    The hard guidelines-consent gate (config.auth.GatedJWTAuth) 403s any user
    whose guidelines_consent_at is null, which is the correct production default
    (nobody is grandfathered — see User.guidelines_consent_at). But the vast
    majority of tests create a plain member via create_user and then exercise an
    unrelated gated endpoint; without this they'd all 403. Stamp consent on
    create so the default test user behaves like a normal, set-up member.

    Tests that specifically exercise the consent gate explicitly set
    guidelines_consent_at = None on their user to opt back into the gated state.
    """
    original = UserManager.create_user

    def create_user(self, phone_number, password=None, **extra_fields):
        extra_fields.setdefault("email", f"{phone_number}@example.test")
        extra_fields.setdefault("guidelines_consent_at", timezone.now())
        extra_fields.setdefault("membership_status", _default_status(extra_fields))
        return original(self, phone_number, password=password, **extra_fields)

    monkeypatch.setattr(UserManager, "create_user", create_user)


@pytest.fixture
def test_user(db):
    user = User.objects.create_user(
        phone_number="+12025550101",
        password="testpass123",
        first_name="Test",
        last_name="Member",
    )
    return user


@pytest.fixture
def auth_headers(test_user):
    return auth_headers_for(test_user)


@pytest.fixture
def vettor_user(db):
    user = User.objects.create_user(
        phone_number="+12025550003",
        password="vettorpass123",
        first_name="Vettor",
    )
    role = Role.objects.create(name="vettor", permissions=[PermissionKey.APPROVE_JOIN_REQUESTS])
    user.roles.add(role)
    return user


@pytest.fixture
def vettor_headers(vettor_user):
    return auth_headers_for(vettor_user)


@pytest.fixture
def surveys_admin(db):
    user = User.objects.create_user(
        phone_number="+12025557100", password="x", first_name="Surveys", last_name="Admin"
    )
    role = Role.objects.create(name="surveys_admin", permissions=[PermissionKey.MANAGE_SURVEYS])
    user.roles.add(role)
    return user


@pytest.fixture
def surveys_admin_headers(surveys_admin):
    return auth_headers_for(surveys_admin)


@pytest.fixture
def feedback_survey(db):
    return Survey.objects.create(
        title="official feedback", slug="official-feedback", feedback_event_type=EventType.OFFICIAL
    )


@pytest.fixture
def manage_users_user(db):
    user = User.objects.create_user(
        phone_number="+12025550010",
        password="adminpass123",
        first_name="Admin",
        last_name="User",
    )
    role = Role.objects.create(
        name="admin_mgr",
        permissions=[PermissionKey.MANAGE_USERS],
    )
    user.roles.add(role)
    return user


@pytest.fixture
def manage_users_headers(manage_users_user):
    return auth_headers_for(manage_users_user)


@pytest.fixture
def manage_roles_user(db):
    user = User.objects.create_user(
        phone_number="+12025550011",
        password="rolemgrpass123",
        first_name="Role",
        last_name="Manager",
    )
    role = Role.objects.create(
        name="role_mgr",
        permissions=[PermissionKey.MANAGE_USERS, PermissionKey.MANAGE_ROLES],
    )
    user.roles.add(role)
    return user


@pytest.fixture
def manage_roles_headers(manage_roles_user):
    return auth_headers_for(manage_roles_user)


@pytest.fixture
def manage_roles_only_user(db):
    user = User.objects.create_user(
        phone_number="+12025550012",
        password="rolemgrpass123",
        first_name="Role",
        last_name="OnlyManager",
    )
    role = Role.objects.create(name="role_mgr_only", permissions=[PermissionKey.MANAGE_ROLES])
    user.roles.add(role)
    return user


@pytest.fixture
def manage_roles_only_headers(manage_roles_only_user):
    return auth_headers_for(manage_roles_only_user)


@pytest.fixture
def manage_events_user(db):
    user = User.objects.create_user(
        phone_number="+14155551234",
        password="eventmanagerpass123",
        first_name="Event",
        last_name="Manager",
    )
    role = Role.objects.create(name="event_manager", permissions=[PermissionKey.MANAGE_EVENTS])
    user.roles.add(role)
    return user


@pytest.fixture
def manage_events_headers(manage_events_user):
    return auth_headers_for(manage_events_user)


@pytest.fixture
def needs_onboarding_user(db):
    return User.objects.create_user(
        phone_number="+12025550110",
        password="x",
        first_name="",
        needs_onboarding=True,
    )


@pytest.fixture
def needs_onboarding_auth_headers(needs_onboarding_user):
    return auth_headers_for(needs_onboarding_user)


@pytest.fixture
def sample_join_request(db):
    q = JoinFormQuestion.objects.filter(required=True).first()
    answers = {}
    if q:
        answers[str(q.id)] = {"label": q.label, "answer": "I believe in collective liberation."}
    return JoinRequest.objects.create(
        first_name="Sprout",
        last_name="Seedling",
        phone_number="+16505551234",
        email="sprout@example.com",
        custom_answers=answers,
    )


@pytest.fixture
def fake_email_sender(monkeypatch):
    """Replace the cached email sender with a Mock so integration tests can assert sends.

    Yields the Mock so tests can inspect call args and tweak return values.
    """
    fake = MagicMock()
    fake.send.return_value = SendResult(success=True, provider_message_id="test_msg")

    # Prime every stream so the fixture serves transactional and bulk callers alike.
    monkeypatch.setattr(
        email_sender_module,
        "_cached_senders",
        dict.fromkeys(email_sender_module.EmailStream, fake),
    )
    yield fake
    # monkeypatch auto-cleans up.


@pytest.fixture
def year(db):
    return PlanningYear.create_with_default_slots(2027)


@pytest.fixture
def slot(year):
    return year.slots.first()


@pytest.fixture
def planner(db):
    return make_user(PermissionKey.VIEW_EVENT_PLANNING)


@pytest.fixture
def coordinator(db):
    return make_user(PermissionKey.MANAGE_EVENT_PLANNING)
