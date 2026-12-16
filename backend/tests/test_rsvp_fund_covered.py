import pytest
from community.models import EventRSVP, RSVPStatus
from users.permissions import PermissionKey

from tests._auth import auth_headers_for
from tests._payment_helpers import create_paid_event
from tests._users import make_user

FUND_URL = "/api/community/events/{event_id}/rsvps/{user_id}/fund-covered/"
PAYMENT_URL = "/api/community/events/{event_id}/rsvps/{user_id}/payment/"


def _patch(api_client, url, body, actor):
    return api_client.patch(url, body, content_type="application/json", **auth_headers_for(actor))


def _setup(**guest_rsvp):
    host = make_user()
    event = create_paid_event(created_by=host)
    guest = make_user()
    rsvp = EventRSVP.objects.create(
        event=event, user=guest, status=RSVPStatus.ATTENDING, **guest_rsvp
    )
    return host, event, guest, rsvp


@pytest.mark.django_db
class TestFundCovered:
    def test_cover_marks_guest_payment_verified(self, api_client):
        _, event, guest, rsvp = _setup()
        admin = make_user(PermissionKey.MANAGE_USERS)
        response = _patch(
            api_client,
            FUND_URL.format(event_id=event.id, user_id=guest.id),
            {"covered": True},
            admin,
        )
        assert response.status_code == 200
        rsvp.refresh_from_db()
        assert rsvp.payment_verified_at is not None
        assert rsvp.paid_confirmed_at is not None
        assert rsvp.payment_verified_by == admin
        assert rsvp.fund_covered_at is not None
        assert rsvp.fund_covered_by == admin

    def test_response_shows_only_payment_verified(self, api_client):
        host, event, guest, _ = _setup()
        admin = make_user(PermissionKey.MANAGE_USERS)
        response = _patch(
            api_client,
            FUND_URL.format(event_id=event.id, user_id=guest.id),
            {"covered": True},
            admin,
        )
        assert "fund" not in response.content.decode()
        guests = api_client.get(
            f"/api/community/events/{event.id}/", **auth_headers_for(host)
        ).json()["guests"]
        assert next(g for g in guests if g["user_id"] == str(guest.id))["payment_verified"] is True

    def test_requires_manage_users(self, api_client):
        host, event, guest, rsvp = _setup()
        response = _patch(
            api_client,
            FUND_URL.format(event_id=event.id, user_id=guest.id),
            {"covered": True},
            host,
        )
        assert response.status_code == 403
        rsvp.refresh_from_db()
        assert rsvp.fund_covered_at is None
        assert rsvp.payment_verified_at is None

    def test_missing_rsvp_is_404(self, api_client):
        _, event, _, _ = _setup()
        admin = make_user(PermissionKey.MANAGE_USERS)
        other = make_user()
        response = _patch(
            api_client,
            FUND_URL.format(event_id=event.id, user_id=other.id),
            {"covered": True},
            admin,
        )
        assert response.status_code == 404

    def test_uncover_keeps_verification(self, api_client):
        _, event, guest, rsvp = _setup()
        admin = make_user(PermissionKey.MANAGE_USERS)
        url = FUND_URL.format(event_id=event.id, user_id=guest.id)
        _patch(api_client, url, {"covered": True}, admin)
        assert _patch(api_client, url, {"covered": False}, admin).status_code == 200
        rsvp.refresh_from_db()
        assert rsvp.fund_covered_at is None
        assert rsvp.fund_covered_by is None
        assert rsvp.payment_verified_at is not None

    def test_unverify_clears_fund_mark(self, api_client):
        host, event, guest, rsvp = _setup()
        admin = make_user(PermissionKey.MANAGE_USERS)
        _patch(
            api_client,
            FUND_URL.format(event_id=event.id, user_id=guest.id),
            {"covered": True},
            admin,
        )
        _patch(
            api_client,
            PAYMENT_URL.format(event_id=event.id, user_id=guest.id),
            {"paid_confirmed": False},
            host,
        )
        rsvp.refresh_from_db()
        assert rsvp.payment_verified_at is None
        assert rsvp.fund_covered_at is None
