from datetime import timedelta

import pytest
from community.models import (
    Event,
    EventStatus,
    EventType,
    JoinRequest,
    JoinRequestStatus,
    PageVisibility,
)
from community.validation import Code
from django.utils import timezone
from users.models import MembershipStatus, User

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for


def _event(title, event_type, visibility=PageVisibility.PUBLIC, *, host):
    return Event.objects.create(
        title=title,
        start_datetime=timezone.now() + timedelta(days=3),
        end_datetime=timezone.now() + timedelta(days=3, hours=2),
        location="123 Sprout Lane",
        whatsapp_link="https://chat.whatsapp.com/abc",
        event_type=event_type,
        visibility=visibility,
        status=EventStatus.ACTIVE,
        rsvp_enabled=True,
        created_by=host,
    )


@pytest.fixture
def host(db):
    return User.objects.create_user(phone_number="+12025557100", first_name="Host")


@pytest.fixture
def tentative_user(db):
    user = User.objects.create(
        phone_number="+16505551234",
        first_name="Sprout",
        email="sprout@example.com",
        membership_status=MembershipStatus.TENTATIVE,
        guidelines_consent_at=timezone.now(),
    )
    JoinRequest.objects.create(
        first_name="Sprout",
        phone_number=user.phone_number,
        email=user.email,
        user=user,
        status=JoinRequestStatus.TENTATIVE,
    )
    return user


@pytest.fixture
def attendance_paused_member(db):
    return User.objects.create(
        phone_number="+16505551235",
        email="paused@example.test",
        first_name="Paused",
        membership_status=MembershipStatus.ATTENDANCE_PAUSED,
        attendance_paused_at=timezone.now(),
        guidelines_consent_at=timezone.now(),
    )


LIMITED_USER_FIXTURES = pytest.mark.parametrize(
    "fixture", ["tentative_user", "attendance_paused_member"]
)


@pytest.mark.django_db
class TestCheckPhoneTentative:
    @LIMITED_USER_FIXTURES
    def test_limited_user_can_reach_the_login_step(self, api_client, request, fixture):
        user = request.getfixturevalue(fixture)
        response = api_client.post(
            "/api/community/check-phone/",
            {"phone_number": user.phone_number},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["status"] == "member"

    @LIMITED_USER_FIXTURES
    def test_archived_limited_user_stays_unknown(self, api_client, request, fixture):
        user = request.getfixturevalue(fixture)
        user.archived_at = timezone.now()
        user.save(update_fields=["archived_at"])
        response = api_client.post(
            "/api/community/check-phone/",
            {"phone_number": user.phone_number},
            content_type="application/json",
        )
        assert response.json()["status"] == "unknown"

    def test_plain_non_member_without_tentative_request_stays_unknown(self, api_client, db):
        User.objects.create(
            phone_number="+16505559999",
            email="guest@example.test",
            first_name="Guest",
            membership_status=MembershipStatus.NONE,
        )
        response = api_client.post(
            "/api/community/check-phone/",
            {"phone_number": "+16505559999"},
            content_type="application/json",
        )
        assert response.json()["status"] == "unknown"


@pytest.mark.django_db
class TestTentativeEventAccess:
    def test_official_event_detail_unlocks_member_fields(self, api_client, tentative_user, host):
        event = _event("Official", EventType.OFFICIAL, host=host)
        response = api_client.get(
            f"/api/community/events/{event.id}/", **auth_headers_for(tentative_user)
        )
        assert response.status_code == 200
        assert response.json()["whatsapp_link"] == "https://chat.whatsapp.com/abc"

    def test_club_event_detail_unlocks_member_fields(self, api_client, tentative_user, host):
        event = _event("Club", EventType.CLUB, host=host)
        response = api_client.get(
            f"/api/community/events/{event.id}/", **auth_headers_for(tentative_user)
        )
        assert response.status_code == 200
        assert response.json()["whatsapp_link"] == "https://chat.whatsapp.com/abc"

    def test_members_only_club_event_is_visible(self, api_client, tentative_user, host):
        event = _event("Club", EventType.CLUB, PageVisibility.MEMBERS_ONLY, host=host)
        response = api_client.get(
            f"/api/community/events/{event.id}/", **auth_headers_for(tentative_user)
        )
        assert response.status_code == 200

    def test_public_community_event_hides_member_fields(self, api_client, tentative_user, host):
        event = _event("Potluck", EventType.COMMUNITY, host=host)
        response = api_client.get(
            f"/api/community/events/{event.id}/", **auth_headers_for(tentative_user)
        )
        assert response.status_code == 200
        assert response.json()["whatsapp_link"] == ""

    def test_members_only_community_event_is_hidden(self, api_client, tentative_user, host):
        event = _event("Private", EventType.COMMUNITY, PageVisibility.MEMBERS_ONLY, host=host)
        response = api_client.get(
            f"/api/community/events/{event.id}/", **auth_headers_for(tentative_user)
        )
        assert response.status_code == 404

    def test_list_includes_official_club_and_public_community(
        self, api_client, tentative_user, host
    ):
        _event("Official", EventType.OFFICIAL, host=host)
        _event("Club", EventType.CLUB, PageVisibility.MEMBERS_ONLY, host=host)
        _event("Potluck", EventType.COMMUNITY, host=host)
        _event("Private", EventType.COMMUNITY, PageVisibility.MEMBERS_ONLY, host=host)
        response = api_client.get("/api/community/events/", **auth_headers_for(tentative_user))
        assert response.status_code == 200
        titles = {e["title"] for e in response.json()}
        assert titles == {"Official", "Club", "Potluck"}

    def test_list_gates_member_fields_per_event_type(self, api_client, tentative_user, host):
        _event("Official", EventType.OFFICIAL, host=host)
        _event("Potluck", EventType.COMMUNITY, host=host)
        response = api_client.get("/api/community/events/", **auth_headers_for(tentative_user))
        by_title = {e["title"]: e for e in response.json()}
        assert by_title["Official"]["location"] == "123 Sprout Lane"
        assert by_title["Potluck"]["location"] == ""

    @pytest.mark.parametrize("rsvper", ["tentative_user", "attendance_paused_member"])
    def test_can_rsvp_to_official_event(self, api_client, request, rsvper, host):
        event = _event("Official", EventType.OFFICIAL, host=host)
        response = api_client.post(
            f"/api/community/events/{event.id}/rsvp/",
            {"status": "attending"},
            content_type="application/json",
            **auth_headers_for(request.getfixturevalue(rsvper)),
        )
        assert response.status_code == 200

    @pytest.mark.parametrize("rsvper", ["tentative_user", "attendance_paused_member"])
    def test_cannot_rsvp_to_community_event(self, api_client, request, rsvper, host):
        event = _event("Potluck", EventType.COMMUNITY, host=host)
        response = api_client.post(
            f"/api/community/events/{event.id}/rsvp/",
            {"status": "attending"},
            content_type="application/json",
            **auth_headers_for(request.getfixturevalue(rsvper)),
        )
        assert response.status_code == 403

    def test_cannot_create_an_event(self, api_client, tentative_user):
        response = api_client.post(
            "/api/community/events/",
            {
                "title": "Sprout's Potluck",
                "start_datetime": (timezone.now() + timedelta(days=5)).isoformat(),
                "event_type": EventType.COMMUNITY,
                "visibility": PageVisibility.PUBLIC,
                "status": EventStatus.ACTIVE,
            },
            content_type="application/json",
            **auth_headers_for(tentative_user),
        )
        assert response.status_code == 403
        assert not Event.objects.filter(title="Sprout's Potluck").exists()

    def test_cannot_create_a_draft_event(self, api_client, tentative_user):
        response = api_client.post(
            "/api/community/events/",
            {
                "title": "Sprout's Draft",
                "event_type": EventType.COMMUNITY,
                "visibility": PageVisibility.PUBLIC,
                "status": EventStatus.DRAFT,
            },
            content_type="application/json",
            **auth_headers_for(tentative_user),
        )
        assert response.status_code == 403

    def test_member_can_still_create_an_event(self, api_client, test_user):
        response = api_client.post(
            "/api/community/events/",
            {
                "title": "Member Potluck",
                "start_datetime": (timezone.now() + timedelta(days=5)).isoformat(),
                "event_type": EventType.COMMUNITY,
                "visibility": PageVisibility.PUBLIC,
                "status": EventStatus.ACTIVE,
            },
            content_type="application/json",
            **auth_headers_for(test_user),
        )
        assert response.status_code == 201

    def test_member_still_sees_everything(self, api_client, test_user, host):
        _event("Official", EventType.OFFICIAL, host=host)
        _event("Private", EventType.COMMUNITY, PageVisibility.MEMBERS_ONLY, host=host)
        response = api_client.get("/api/community/events/", **auth_headers_for(test_user))
        titles = {e["title"] for e in response.json()}
        assert titles == {"Official", "Private"}


def _ics(api_client, event, user):
    response = api_client.get(f"/api/community/events/{event.id}/ics/", **auth_headers_for(user))
    return response.status_code, response.content.decode().replace("\r\n ", "")


@pytest.mark.django_db
class TestLimitedEventIcs:
    @LIMITED_USER_FIXTURES
    def test_members_only_community_event_is_hidden(self, api_client, request, fixture, host):
        event = _event("Private", EventType.COMMUNITY, PageVisibility.MEMBERS_ONLY, host=host)
        status, _ = _ics(api_client, event, request.getfixturevalue(fixture))
        assert status == 404

    @LIMITED_USER_FIXTURES
    def test_public_community_event_hides_member_fields(self, api_client, request, fixture, host):
        event = _event("Potluck", EventType.COMMUNITY, host=host)
        status, body = _ics(api_client, event, request.getfixturevalue(fixture))
        assert status == 200
        assert "Potluck" in body
        assert "123 Sprout Lane" not in body
        assert "chat.whatsapp.com/abc" not in body

    @pytest.mark.parametrize(
        ("event_type", "visibility"),
        [
            (EventType.OFFICIAL, PageVisibility.PUBLIC),
            (EventType.CLUB, PageVisibility.MEMBERS_ONLY),
        ],
    )
    def test_official_and_club_keep_full_details(
        self, api_client, tentative_user, host, event_type, visibility
    ):
        event = _event("Meetup", event_type, visibility, host=host)
        status, body = _ics(api_client, event, tentative_user)
        assert status == 200
        assert "123 Sprout Lane" in body
        assert "WhatsApp: https://chat.whatsapp.com/abc" in body

    def test_draft_host_keeps_full_details(self, api_client, tentative_user):
        event = _event(
            "Draft", EventType.COMMUNITY, PageVisibility.MEMBERS_ONLY, host=tentative_user
        )
        event.status = EventStatus.DRAFT
        event.save(update_fields=["status"])
        status, body = _ics(api_client, event, tentative_user)
        assert status == 200
        assert "123 Sprout Lane" in body

    def test_member_sees_members_only_community_details(self, api_client, test_user, host):
        event = _event("Private", EventType.COMMUNITY, PageVisibility.MEMBERS_ONLY, host=host)
        status, body = _ics(api_client, event, test_user)
        assert status == 200
        assert "123 Sprout Lane" in body
        assert "WhatsApp: https://chat.whatsapp.com/abc" in body


@pytest.mark.django_db
class TestTentativeDirectoryAccess:
    def test_directory_is_blocked_for_non_members(self, api_client, tentative_user, test_user):
        response = api_client.get("/api/auth/users/directory/", **auth_headers_for(tentative_user))
        assert response.status_code == 403
        assert_error_code(response, Code.Perm.DENIED)

    def test_member_profile_is_blocked_for_non_members(self, api_client, tentative_user, test_user):
        response = api_client.get(
            f"/api/auth/users/{test_user.id}/profile/", **auth_headers_for(tentative_user)
        )
        assert response.status_code == 403

    def test_directory_still_works_for_members(self, api_client, test_user):
        response = api_client.get("/api/auth/users/directory/", **auth_headers_for(test_user))
        assert response.status_code == 200


@pytest.mark.django_db
class TestLimitedMemberSearch:
    @LIMITED_USER_FIXTURES
    @pytest.mark.parametrize("q", ["", "Test"])
    def test_search_is_blocked_for_limited_users(self, api_client, request, fixture, q, test_user):
        user = request.getfixturevalue(fixture)
        response = api_client.get(f"/api/auth/users/search/?q={q}", **auth_headers_for(user))
        assert response.status_code == 403
        assert_error_code(response, Code.Perm.DENIED)

    def test_search_still_works_for_members(self, api_client, test_user, host):
        response = api_client.get("/api/auth/users/search/?q=Host", **auth_headers_for(test_user))
        assert response.status_code == 200
        assert str(host.id) in {u["id"] for u in response.json()}
