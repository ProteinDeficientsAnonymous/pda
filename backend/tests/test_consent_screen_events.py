import pytest
from audit.models import AuditLogEntry
from users.models import User

from tests._auth import auth_headers_for


def _post(api_client, user, payload):
    return api_client.post(
        "/api/auth/consent-events/",
        data=payload,
        content_type="application/json",
        **auth_headers_for(user),
    )


@pytest.fixture
def unconsented_user(db):
    user = User.objects.create_user(
        phone_number="+12025550411", password="pass", first_name="Pending", last_name=""
    )
    user.guidelines_consent_at = None
    user.save(update_fields=["guidelines_consent_at"])
    return user


@pytest.mark.django_db
class TestConsentScreenEvents:
    @pytest.mark.parametrize(
        ("event", "action"),
        [("viewed", "consent_screen_viewed"), ("declined", "consent_screen_declined")],
    )
    def test_records_event_for_a_user_still_blocked_by_the_gate(
        self, api_client, unconsented_user, django_capture_on_commit_callbacks, event, action
    ):
        with django_capture_on_commit_callbacks(execute=True):
            resp = _post(
                api_client,
                unconsented_user,
                {"event": event, "consent_types": ["guidelines", "attendance_policy"]},
            )
        assert resp.status_code == 204, resp.content
        entry = AuditLogEntry.objects.get(action=action)
        assert entry.actor == unconsented_user
        assert entry.target_id == str(unconsented_user.pk)
        assert entry.details["consent_types"] == ["guidelines", "attendance_policy"]

    def test_rejects_unknown_event(self, api_client, unconsented_user):
        resp = _post(api_client, unconsented_user, {"event": "dismissed"})
        assert resp.status_code == 422
        assert not AuditLogEntry.objects.filter(action__startswith="consent_screen").exists()

    def test_requires_auth(self, api_client):
        resp = api_client.post(
            "/api/auth/consent-events/",
            data={"event": "viewed"},
            content_type="application/json",
        )
        assert resp.status_code == 401
