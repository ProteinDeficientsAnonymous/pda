"""Tests for community endpoints: home, guidelines, check-phone, error report, FAQ."""

import json

import pytest
from community.models import EditablePage, PageVisibility
from users.models import MembershipStatus, User
from users.permissions import PermissionKey

from tests._auth import auth_headers_for
from tests._users import make_user


def _pm(text: str) -> str:
    return json.dumps(
        {
            "type": "doc",
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": text}],
                }
            ],
        }
    )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def manage_guidelines_user(db):
    return make_user(PermissionKey.EDIT_GUIDELINES)


@pytest.fixture
def manage_guidelines_headers(manage_guidelines_user):
    return auth_headers_for(manage_guidelines_user)


@pytest.fixture
def edit_homepage_user(db):
    return make_user(PermissionKey.EDIT_HOMEPAGE)


@pytest.fixture
def edit_homepage_headers(edit_homepage_user):
    return auth_headers_for(edit_homepage_user)


@pytest.fixture
def edit_faq_user(db):
    return make_user(PermissionKey.EDIT_FAQ)


@pytest.fixture
def edit_faq_headers(edit_faq_user):
    return auth_headers_for(edit_faq_user)


# ---------------------------------------------------------------------------
# TestHomePage
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestHomePage:
    def test_get_home_unauthenticated(self, api_client):
        response = api_client.get("/api/community/home/")
        assert response.status_code == 200
        data = response.json()
        assert "content" in data
        assert "updated_at" in data

    def test_get_home_authenticated(self, api_client, auth_headers):
        response = api_client.get("/api/community/home/", **auth_headers)
        assert response.status_code == 200

    def test_update_home_content(self, api_client, edit_homepage_headers):
        response = api_client.patch(
            "/api/community/home/",
            {"content_pm": _pm("New main content")},
            content_type="application/json",
            **edit_homepage_headers,
        )
        assert response.status_code == 200
        assert "New main content" in response.json()["content_html"]

    def test_update_home_requires_permission(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/community/home/",
            {"content_pm": _pm("Blocked")},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 403

    def test_update_home_requires_auth(self, api_client):
        response = api_client.patch(
            "/api/community/home/",
            {"content_pm": _pm("No auth")},
            content_type="application/json",
        )
        assert response.status_code == 401


# ---------------------------------------------------------------------------
# TestGuidelines
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestGuidelines:
    def test_get_guidelines_is_public(self, api_client):
        # Public so join-form applicants can read what they're consenting to.
        response = api_client.get("/api/community/guidelines/")
        assert response.status_code == 200

    def test_update_guidelines_empty_content(self, api_client, manage_guidelines_headers):
        response = api_client.patch(
            "/api/community/guidelines/",
            {"content_pm": ""},
            content_type="application/json",
            **manage_guidelines_headers,
        )
        assert response.status_code == 200
        assert response.json()["content"] == ""

    def test_guidelines_has_updated_at(self, api_client, manage_guidelines_headers, auth_headers):
        api_client.patch(
            "/api/community/guidelines/",
            {"content_pm": _pm("Some content")},
            content_type="application/json",
            **manage_guidelines_headers,
        )
        response = api_client.get("/api/community/guidelines/", **auth_headers)
        assert "updated_at" in response.json()


# ---------------------------------------------------------------------------
# TestCheckPhone
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestCheckPhone:
    def test_check_phone_exists(self, api_client, test_user):
        response = api_client.post(
            "/api/community/check-phone/",
            {"phone_number": test_user.phone_number},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["status"] == "member"

    def test_check_phone_not_exists(self, api_client, db):
        response = api_client.post(
            "/api/community/check-phone/",
            {"phone_number": "+12025559999"},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["status"] == "unknown"

    def test_check_phone_non_member_returns_unknown(self, api_client, db):
        User.objects.create_user(
            phone_number="+12025550188",
            first_name="Public",
            last_name="RSVP",
            membership_status=MembershipStatus.NONE,
        )
        response = api_client.post(
            "/api/community/check-phone/",
            {"phone_number": "+12025550188"},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["status"] == "unknown"

    def test_check_phone_invalid_format_returns_false(self, api_client, db):
        response = api_client.post(
            "/api/community/check-phone/",
            {"phone_number": "not-a-phone"},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["status"] == "unknown"

    def test_check_phone_rate_limited(self, api_client, db):
        # Membership oracle — must be rate limited (Issue 457).
        last_status = None
        for i in range(25):
            resp = api_client.post(
                "/api/community/check-phone/",
                {"phone_number": "+12025559999"},
                content_type="application/json",
            )
            last_status = resp.status_code
            if last_status == 429:
                break
        assert last_status == 429


# ---------------------------------------------------------------------------
# TestEditablePages — visibility gating + visibility validation (Issue 455)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestEditablePages:
    def _create_page(self, slug, visibility):
        page = EditablePage.get_or_create_page(slug)
        page.visibility = visibility
        page.save(update_fields=["visibility"])
        return page

    def test_public_page_served_to_anon(self, api_client, db):
        self._create_page("about", PageVisibility.PUBLIC)
        response = api_client.get("/api/community/pages/about/")
        assert response.status_code == 200

    def test_members_only_page_blocked_for_anon(self, api_client, db):
        self._create_page("about", PageVisibility.MEMBERS_ONLY)
        response = api_client.get("/api/community/pages/about/")
        assert response.status_code == 403

    def test_invite_only_page_blocked_for_anon(self, api_client, db):
        # Previously only MEMBERS_ONLY was gated, so INVITE_ONLY leaked to anon.
        self._create_page("about", PageVisibility.INVITE_ONLY)
        response = api_client.get("/api/community/pages/about/")
        assert response.status_code == 403

    def test_invite_only_page_served_to_authed(self, api_client, auth_headers, db):
        self._create_page("about", PageVisibility.INVITE_ONLY)
        response = api_client.get("/api/community/pages/about/", **auth_headers)
        assert response.status_code == 200

    def test_update_page_rejects_invalid_visibility(
        self, api_client, manage_guidelines_headers, db
    ):
        response = api_client.patch(
            "/api/community/pages/about/",
            {"visibility": "everyone-please"},
            content_type="application/json",
            **manage_guidelines_headers,
        )
        assert response.status_code == 400

    def test_update_page_accepts_valid_visibility(self, api_client, manage_guidelines_headers, db):
        response = api_client.patch(
            "/api/community/pages/about/",
            {"visibility": PageVisibility.MEMBERS_ONLY},
            content_type="application/json",
            **manage_guidelines_headers,
        )
        assert response.status_code == 200
        assert response.json()["visibility"] == PageVisibility.MEMBERS_ONLY


# ---------------------------------------------------------------------------
# TestErrorReport
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestErrorReport:
    def test_error_report_success(self, api_client, auth_headers):
        response = api_client.post(
            "/api/community/error-report/",
            {
                "error": "Something broke",
                "stack_trace": "at line 42",
                "context": "home screen",
            },
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 201
        assert response.json()["detail"] == "Error report received."

    def test_error_report_requires_auth(self, api_client):
        response = api_client.post(
            "/api/community/error-report/",
            {"error": "Something broke"},
            content_type="application/json",
        )
        assert response.status_code == 401

    def test_error_report_minimal_fields(self, api_client, auth_headers):
        response = api_client.post(
            "/api/community/error-report/",
            {"error": "Minimal error"},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 201

    def test_error_report_error_too_long(self, api_client, auth_headers):
        response = api_client.post(
            "/api/community/error-report/",
            {"error": "x" * 2001},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 422

    def test_error_report_stack_trace_too_long(self, api_client, auth_headers):
        response = api_client.post(
            "/api/community/error-report/",
            {"error": "err", "stack_trace": "x" * 10001},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 422

    def test_error_report_with_enriched_fields(self, api_client, auth_headers):
        response = api_client.post(
            "/api/community/error-report/",
            {
                "error": "Something broke",
                "stack_trace": "at line 42",
                "context": "global",
                "route": "/calendar",
                "user_agent": "Mozilla/5.0",
                "app_version": "abc123",
                "client_timestamp": "2026-04-06T12:00:00Z",
            },
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 201
        assert response.json()["detail"] == "Error report received."


# ---------------------------------------------------------------------------
# TestFAQ
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestFAQ:
    def test_get_faq_authenticated(self, api_client, auth_headers):
        response = api_client.get("/api/community/faq/", **auth_headers)
        assert response.status_code == 200
        assert "content" in response.json()
        assert "updated_at" in response.json()

    def test_get_faq_unauthenticated(self, api_client):
        response = api_client.get("/api/community/faq/")
        assert response.status_code == 200
        assert "content" in response.json()
        assert "updated_at" in response.json()

    def test_update_faq_content(self, api_client, edit_faq_headers):
        response = api_client.patch(
            "/api/community/faq/",
            {"content_pm": _pm("New FAQ content")},
            content_type="application/json",
            **edit_faq_headers,
        )
        assert response.status_code == 200
        assert "New FAQ content" in response.json()["content_html"]

    def test_update_faq_requires_edit_faq_permission(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/community/faq/",
            {"content_pm": _pm("Should be denied")},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 403

    def test_update_faq_requires_auth(self, api_client):
        response = api_client.patch(
            "/api/community/faq/",
            {"content_pm": _pm("No auth")},
            content_type="application/json",
        )
        assert response.status_code == 401


@pytest.mark.django_db
class TestInPersonPolicy:
    url = "/api/community/in-person-policy/"

    def test_get_unauthenticated_has_seeded_content(self, api_client):
        response = api_client.get(self.url)
        assert response.status_code == 200
        body = response.json()
        assert "why we ask" in body["content_html"]
        assert '<a href="/calendar">' in body["content_html"]
        assert "why we ask" in body["content_pm"]

    def test_update_with_permission(self, api_client):
        headers = auth_headers_for(make_user(PermissionKey.EDIT_IN_PERSON_POLICY))
        response = api_client.patch(
            self.url,
            {"content_pm": _pm("New policy")},
            content_type="application/json",
            **headers,
        )
        assert response.status_code == 200
        assert "New policy" in response.json()["content_html"]

    def test_update_requires_permission(self, api_client, auth_headers):
        response = api_client.patch(
            self.url,
            {"content_pm": _pm("denied")},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 403

    def test_update_requires_auth(self, api_client):
        response = api_client.patch(
            self.url, {"content_pm": _pm("x")}, content_type="application/json"
        )
        assert response.status_code == 401
