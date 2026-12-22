import pytest
from audit.models import AuditLogEntry
from community.models import EventRSVP
from community.validation import Code
from users.models import MembershipStatus, User

from tests._public_rsvp_helpers import first_code, make_official_event, make_public_rsvper, post


@pytest.fixture
def official_event(db):
    return make_official_event()


def _member(email="sam@example.com"):
    return User.objects.create_user(
        phone_number="+14155550555",
        first_name="A",
        last_name="Member",
        email=email,
        membership_status=MembershipStatus.ACTIVE_MEMBER,
    )


def _collision_audits():
    return AuditLogEntry.objects.filter(action="public_rsvp_email_collision").count()


@pytest.mark.django_db
class TestMemberEmailCollision:
    def test_new_phone_with_member_email_says_it_has_an_account(
        self, api_client, official_event, fake_email_sender
    ):
        _member()

        response = post(api_client, official_event)

        assert response.status_code == 409
        assert first_code(response) == Code.Event.EMAIL_HAS_ACCOUNT
        assert not User.objects.filter(phone_number="+14155550123").exists()
        assert _collision_audits() == 1
        fake_email_sender.send.assert_not_called()

    def test_falls_back_to_generic_past_the_per_account_cap(
        self, api_client, official_event, fake_email_sender
    ):
        _member()

        codes = [first_code(post(api_client, official_event)) for _ in range(4)]

        assert codes == [Code.Event.EMAIL_HAS_ACCOUNT] * 3 + [Code.Event.RSVP_COULD_NOT_BE_CREATED]
        assert _collision_audits() == 4


@pytest.mark.django_db
class TestNonMemberEmailCollision:
    def test_new_phone_with_rsvper_email_says_it_is_on_another_rsvp(
        self, api_client, official_event, fake_email_sender
    ):
        make_public_rsvper("+14155550999", "sam@example.com")

        response = post(api_client, official_event)

        assert response.status_code == 409
        assert first_code(response) == Code.Event.EMAIL_ON_OTHER_RSVP
        assert not EventRSVP.objects.exists()
        assert _collision_audits() == 1
        fake_email_sender.send.assert_not_called()

    def test_known_phone_without_an_email_keeps_the_generic_code(
        self, api_client, official_event, fake_email_sender
    ):
        make_public_rsvper("+14155550123", "")
        make_public_rsvper("+14155550999", "sam@example.com")

        response = post(api_client, official_event)

        assert response.status_code == 409
        assert first_code(response) == Code.Event.RSVP_COULD_NOT_BE_CREATED
        assert not EventRSVP.objects.exists()
