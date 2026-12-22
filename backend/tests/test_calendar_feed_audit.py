import pytest
from audit.models import AuditLogEntry, AuditTargetType
from django.utils import timezone
from users.models import MembershipStatus

FEED = "/api/community/calendar/feed/"
GOOGLE_UA = "Google-Calendar-Importer"


@pytest.fixture
def token(api_client, auth_headers):
    return api_client.post("/api/community/calendar/token/", **auth_headers).json()["token"]


@pytest.fixture
def fetch(api_client, token, django_capture_on_commit_callbacks):
    def _fetch(feed_token=token):
        with django_capture_on_commit_callbacks(execute=True):
            return api_client.get(f"{FEED}?token={feed_token}", HTTP_USER_AGENT=GOOGLE_UA)

    return _fetch


@pytest.mark.django_db
class TestCalendarFeedAudit:
    def test_fetch_audited_once_per_day(self, fetch, test_user, token):
        assert fetch().status_code == 200
        assert fetch().status_code == 200

        entry = AuditLogEntry.objects.get()
        assert entry.action == "calendar_feed_fetched"
        assert entry.target_type == AuditTargetType.USER
        assert entry.target_id == str(test_user.pk)
        assert entry.details == {"user_id": str(test_user.pk), "user_agent": GOOGLE_UA}
        assert token not in str(entry.details)

    @pytest.mark.parametrize(
        "field,value,reason",
        [
            ("archived_at", timezone.now(), MembershipStatus.ARCHIVED),
            (
                "membership_status",
                MembershipStatus.GUIDELINES_PAUSED,
                MembershipStatus.GUIDELINES_PAUSED,
            ),
        ],
    )
    def test_blocked_fetch_audited_with_reason(self, fetch, test_user, field, value, reason):
        setattr(test_user, field, value)
        test_user.save(update_fields=[field])

        assert fetch().status_code == 403
        assert fetch().status_code == 403

        entry = AuditLogEntry.objects.get()
        assert entry.action == "calendar_feed_blocked"
        assert entry.target_id == str(test_user.pk)
        assert entry.details == {
            "user_id": str(test_user.pk),
            "user_agent": GOOGLE_UA,
            "reason": reason,
        }

    def test_unknown_token_not_audited(self, fetch):
        assert fetch("bogus-token").status_code == 403
        assert not AuditLogEntry.objects.exists()
