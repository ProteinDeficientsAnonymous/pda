import pytest
from community.validation import ValidationException
from django.db import IntegrityError
from users.helpers import check_and_set_email, normalize_email
from users.models import User


@pytest.mark.django_db
class TestUserModel:
    def test_create_user_with_phone_number(self):
        user = User.objects.create_user(
            phone_number="+15550001001",
            password="testpass123",
            first_name="Test",
            last_name="Member",
        )
        assert user.phone_number == "+15550001001"
        assert user.full_name == "Test Member"
        assert user.check_password("testpass123")

    def test_username_field_is_phone_number(self):
        assert User.USERNAME_FIELD == "phone_number"

    def test_user_has_first_last_name_fields(self):
        assert hasattr(User, "first_name")
        assert hasattr(User, "last_name")
        assert User.username is None

    def test_email_is_optional(self):
        user = User.objects.create_user(
            phone_number="+15550001002",
            password="testpass123",
            email=None,
        )
        assert user.email is None
        user.refresh_from_db()
        assert user.email is None

    def test_str_returns_display_name_or_phone(self):
        user = User.objects.create_user(
            phone_number="+15550001003",
            password="testpass123",
            first_name="Alex",
            last_name="R",
        )
        assert str(user) == "Alex R"

        user_no_name = User.objects.create_user(
            phone_number="+15550001004",
            password="testpass123",
        )
        assert str(user_no_name) == "+15550001004"

    def test_create_superuser(self):
        user = User.objects.create_superuser(
            phone_number="+15550001005",
            password="adminpass123",
            first_name="Admin",
        )
        assert user.is_staff
        assert user.is_superuser
        assert user.phone_number == "+15550001005"

    def test_phone_number_is_required(self):
        with pytest.raises(ValueError, match="Phone number is required"):
            User.objects.create_user(phone_number="", password="testpass123")

    def test_save_normalizes_non_canonical_phone_number(self):
        user = User.objects.create_user(
            phone_number="(415) 555-0199", password="testpass123", first_name="A"
        )
        assert user.phone_number == "+14155550199"
        user.refresh_from_db()
        assert user.phone_number == "+14155550199"


@pytest.mark.django_db
class TestUserEmailField:
    def test_two_users_with_null_email_allowed(self):
        User.objects.create_user(phone_number="+12025550101", first_name="a", email=None)
        # Should NOT raise IntegrityError — multiple NULLs allowed.
        User.objects.create_user(phone_number="+12025550102", first_name="b", email=None)

    def test_duplicate_non_null_email_rejected(self):
        User.objects.create_user(
            phone_number="+12025550101", first_name="a", email="dup@example.com"
        )
        with pytest.raises(IntegrityError):
            User.objects.create_user(
                phone_number="+12025550102", first_name="b", email="dup@example.com"
            )

    def test_save_lowercases_email(self):
        user = User.objects.create_user(
            phone_number="+12025550101", first_name="a", email=" Foo@X.org "
        )
        user.refresh_from_db()
        assert user.email == "foo@x.org"

    def test_save_keeps_blank_and_none(self):
        blank = User.objects.create_user(phone_number="+12025550101", first_name="a", email="")
        none = User.objects.create_user(phone_number="+12025550102", first_name="b", email=None)
        assert blank.email == ""
        assert none.email is None

    def test_emails_differing_by_case_rejected_at_db(self):
        User.objects.create_user(phone_number="+12025550101", first_name="a", email="a@x.org")
        other = User.objects.create_user(phone_number="+12025550102", first_name="b", email=None)
        with pytest.raises(IntegrityError):
            User.objects.filter(pk=other.pk).update(email="A@X.org")

    def test_emails_differing_by_case_rejected_on_save(self):
        User.objects.create_user(phone_number="+12025550101", first_name="a", email="a@x.org")
        with pytest.raises(IntegrityError):
            User.objects.create_user(phone_number="+12025550102", first_name="b", email="A@X.org")


@pytest.mark.django_db
class TestCheckAndSetEmail:
    def test_assigns_normalized(self):
        u = User(phone_number="+12025550101", first_name="a")
        check_and_set_email(u, "Foo@Example.COM")
        assert u.email == "foo@example.com"

    def test_blank_assigns_none(self):
        u = User(phone_number="+12025550101", first_name="a")
        check_and_set_email(u, "  ")
        assert u.email is None

    def test_raises_on_collision(self):
        User.objects.create_user(
            phone_number="+12025550199", first_name="other", email="taken@example.com"
        )
        target = User(phone_number="+12025550101", first_name="a")
        with pytest.raises(ValidationException):
            check_and_set_email(target, "Taken@Example.com")

    def test_exclude_pk_allows_self_update(self):
        existing = User.objects.create_user(
            phone_number="+12025550101", first_name="a", email="me@example.com"
        )
        # Should not raise — same user re-submitting their own email
        check_and_set_email(existing, "Me@Example.com", exclude_pk=existing.pk)
        assert existing.email == "me@example.com"


class TestNormalizeEmail:
    def test_lowercases(self):
        assert normalize_email("Foo@Example.COM") == "foo@example.com"

    def test_strips_whitespace(self):
        assert normalize_email("  foo@example.com  ") == "foo@example.com"

    def test_blank_returns_none(self):
        assert normalize_email("") is None
        assert normalize_email("   ") is None
        assert normalize_email(None) is None
