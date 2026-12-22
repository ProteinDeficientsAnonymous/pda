"""Tests for PATCH /api/auth/me/ (update profile)."""

import pytest
from users.models import User


@pytest.mark.django_db
class TestUpdateMe:
    def test_update_me_invalid_email_rejected(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/auth/me/",
            {"email": "notanemail"},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 422

    def test_update_me_valid_email_accepted(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/auth/me/",
            {"email": "valid@example.com"},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["email"] == "valid@example.com"

    def test_update_me_empty_email_changes_nothing(self, api_client, auth_headers, test_user):
        before = test_user.email
        response = api_client.patch(
            "/api/auth/me/",
            {"email": ""},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        test_user.refresh_from_db()
        assert test_user.email == before

    def test_update_week_start_to_monday(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/auth/me/",
            {"week_start": "monday"},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["week_start"] == "monday"

    def test_update_week_start_invalid_value_rejected(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/auth/me/",
            {"week_start": "wednesday"},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 422

    def test_update_pronouns_accepted(self, api_client, auth_headers, test_user):
        response = api_client.patch(
            "/api/auth/me/",
            {"pronouns": "  they/them  "},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["pronouns"] == "they/them"
        test_user.refresh_from_db()
        assert test_user.pronouns == "they/them"

    def test_update_pronouns_can_be_cleared(self, api_client, auth_headers, test_user):
        test_user.pronouns = "she/her"
        test_user.save(update_fields=["pronouns"])
        response = api_client.patch(
            "/api/auth/me/",
            {"pronouns": ""},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["pronouns"] == ""

    def test_update_pronouns_too_long_rejected(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/auth/me/",
            {"pronouns": "x" * 101},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 422


@pytest.mark.django_db
class TestUpdateBirthday:
    def test_set_birthday_with_year_accepted(self, api_client, auth_headers, test_user):
        response = api_client.patch(
            "/api/auth/me/",
            {"birthday": {"month": 6, "day": 15, "year": 1990}},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["birthday"] == {"month": 6, "day": 15, "year": 1990}
        test_user.refresh_from_db()
        assert (test_user.birthday_month, test_user.birthday_day, test_user.birthday_year) == (
            6,
            15,
            1990,
        )

    def test_set_birthday_without_year_accepted(self, api_client, auth_headers, test_user):
        response = api_client.patch(
            "/api/auth/me/",
            {"birthday": {"month": 6, "day": 15}},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["birthday"] == {"month": 6, "day": 15, "year": None}
        test_user.refresh_from_db()
        assert (test_user.birthday_month, test_user.birthday_day, test_user.birthday_year) == (
            6,
            15,
            None,
        )

    def test_birthday_can_be_cleared(self, api_client, auth_headers, test_user):
        test_user.birthday_month, test_user.birthday_day, test_user.birthday_year = 6, 15, 1990
        test_user.save(update_fields=["birthday_month", "birthday_day", "birthday_year"])
        response = api_client.patch(
            "/api/auth/me/",
            {"birthday": None},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["birthday"] is None
        test_user.refresh_from_db()
        assert (test_user.birthday_month, test_user.birthday_day, test_user.birthday_year) == (
            None,
            None,
            None,
        )

    def test_birthday_omitted_leaves_value_untouched(self, api_client, auth_headers, test_user):
        test_user.birthday_month, test_user.birthday_day, test_user.birthday_year = 6, 15, 1990
        test_user.save(update_fields=["birthday_month", "birthday_day", "birthday_year"])
        response = api_client.patch(
            "/api/auth/me/",
            {"pronouns": "they/them"},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        test_user.refresh_from_db()
        assert (test_user.birthday_month, test_user.birthday_day, test_user.birthday_year) == (
            6,
            15,
            1990,
        )

    def test_malformed_birthday_rejected(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/auth/me/",
            {"birthday": {"month": 13, "day": 15}},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 422

    def test_invalid_day_for_month_rejected(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/auth/me/",
            {"birthday": {"month": 4, "day": 31}},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 422

    def test_leap_day_without_year_accepted(self, api_client, auth_headers, test_user):
        response = api_client.patch(
            "/api/auth/me/",
            {"birthday": {"month": 2, "day": 29}},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["birthday"] == {"month": 2, "day": 29, "year": None}


@pytest.mark.django_db
class TestUpdateVeganniversary:
    def test_set_veganniversary_with_day_accepted(self, api_client, auth_headers, test_user):
        response = api_client.patch(
            "/api/auth/me/",
            {"veganniversary": {"month": 3, "day": 12, "year": 2019}},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["veganniversary"] == {"month": 3, "day": 12, "year": 2019}
        test_user.refresh_from_db()
        assert (
            test_user.veganniversary_month,
            test_user.veganniversary_day,
            test_user.veganniversary_year,
        ) == (3, 12, 2019)

    def test_set_veganniversary_without_day_accepted(self, api_client, auth_headers, test_user):
        response = api_client.patch(
            "/api/auth/me/",
            {"veganniversary": {"month": 6, "year": 2020}},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["veganniversary"] == {"month": 6, "day": None, "year": 2020}
        test_user.refresh_from_db()
        assert (
            test_user.veganniversary_month,
            test_user.veganniversary_day,
            test_user.veganniversary_year,
        ) == (6, None, 2020)

    def test_month_only_rejected(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/auth/me/",
            {"veganniversary": {"month": 6}},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 422

    def test_year_only_rejected(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/auth/me/",
            {"veganniversary": {"year": 2019}},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 422

    def test_veganniversary_can_be_cleared(self, api_client, auth_headers, test_user):
        test_user.veganniversary_month = 3
        test_user.veganniversary_day = 12
        test_user.veganniversary_year = 2019
        test_user.save(
            update_fields=["veganniversary_month", "veganniversary_day", "veganniversary_year"]
        )
        response = api_client.patch(
            "/api/auth/me/",
            {"veganniversary": None},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["veganniversary"] is None
        test_user.refresh_from_db()
        assert (
            test_user.veganniversary_month,
            test_user.veganniversary_day,
            test_user.veganniversary_year,
        ) == (None, None, None)

    def test_veganniversary_omitted_leaves_value_untouched(
        self, api_client, auth_headers, test_user
    ):
        test_user.veganniversary_month = 3
        test_user.veganniversary_day = 12
        test_user.veganniversary_year = 2019
        test_user.save(
            update_fields=["veganniversary_month", "veganniversary_day", "veganniversary_year"]
        )
        response = api_client.patch(
            "/api/auth/me/",
            {"pronouns": "they/them"},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        test_user.refresh_from_db()
        assert (
            test_user.veganniversary_month,
            test_user.veganniversary_day,
            test_user.veganniversary_year,
        ) == (3, 12, 2019)

    def test_invalid_day_for_month_rejected(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/auth/me/",
            {"veganniversary": {"month": 4, "day": 31, "year": 2019}},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 422

    def test_feb_29_non_leap_year_rejected(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/auth/me/",
            {"veganniversary": {"month": 2, "day": 29, "year": 2023}},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 422

    def test_feb_29_leap_year_accepted(self, api_client, auth_headers):
        response = api_client.patch(
            "/api/auth/me/",
            {"veganniversary": {"month": 2, "day": 29, "year": 2020}},
            content_type="application/json",
            **auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["veganniversary"] == {"month": 2, "day": 29, "year": 2020}


@pytest.mark.django_db
class TestPatchMeEmail:
    def test_update_email_lowercases(self, api_client, auth_headers, test_user):
        resp = api_client.patch(
            "/api/auth/me/",
            data={"email": "FOO@Example.com"},
            content_type="application/json",
            **auth_headers,
        )
        assert resp.status_code == 200
        test_user.refresh_from_db()
        assert test_user.email == "foo@example.com"

    def test_duplicate_email_rejected(self, api_client, auth_headers, db):
        User.objects.create_user(
            phone_number="+12025550199", first_name="other", last_name="", email="taken@example.com"
        )
        resp = api_client.patch(
            "/api/auth/me/",
            data={"email": "taken@example.com"},
            content_type="application/json",
            **auth_headers,
        )
        assert resp.status_code == 409
        body = resp.json()
        assert body["detail"][0]["code"] == "email.already_exists"

    def test_duplicate_email_case_insensitive(self, api_client, auth_headers, db):
        User.objects.create_user(
            phone_number="+12025550199", first_name="other", last_name="", email="taken@example.com"
        )
        resp = api_client.patch(
            "/api/auth/me/",
            data={"email": "Taken@Example.com"},
            content_type="application/json",
            **auth_headers,
        )
        assert resp.status_code == 409
        assert resp.json()["detail"][0]["code"] == "email.already_exists"

    def test_opt_out_of_whatsapp_reminders(self, api_client, auth_headers, test_user):
        resp = api_client.patch(
            "/api/auth/me/",
            data={"whatsapp_reminder_opt_out": True},
            content_type="application/json",
            **auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["whatsapp_reminder_opt_out"] is True
        test_user.refresh_from_db()
        assert test_user.whatsapp_reminder_opt_out is True

    def test_opt_back_in_to_whatsapp_reminders(self, api_client, auth_headers, test_user):
        test_user.whatsapp_reminder_opt_out = True
        test_user.save()
        resp = api_client.patch(
            "/api/auth/me/",
            data={"whatsapp_reminder_opt_out": False},
            content_type="application/json",
            **auth_headers,
        )
        assert resp.status_code == 200
        test_user.refresh_from_db()
        assert test_user.whatsapp_reminder_opt_out is False

    def test_opt_out_of_attendance_nudges(self, api_client, auth_headers, test_user):
        resp = api_client.patch(
            "/api/auth/me/",
            data={"attendance_nudge_opt_out": True},
            content_type="application/json",
            **auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["attendance_nudge_opt_out"] is True
        test_user.refresh_from_db()
        assert test_user.attendance_nudge_opt_out is True

    def test_opt_out_of_monthly_digest(self, api_client, auth_headers, test_user):
        resp = api_client.patch(
            "/api/auth/me/",
            data={"monthly_digest_opt_out": True},
            content_type="application/json",
            **auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["monthly_digest_opt_out"] is True
        test_user.refresh_from_db()
        assert test_user.monthly_digest_opt_out is True
