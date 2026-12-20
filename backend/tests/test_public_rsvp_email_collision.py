import pytest
from audit.models import AuditLogEntry
from community.models import EventRSVP
from community.validation import Code
from notifications.email_sender import SendResult
from users.models import MagicLoginToken, MembershipStatus, PublicRsvpToken, User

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
    def test_new_phone_with_member_email_gets_a_login_link(
        self, api_client, official_event, fake_email_sender
    ):
        member = _member()

        response = post(api_client, official_event)

        assert response.status_code == 409
        assert first_code(response) == Code.Event.SIGN_IN_LINK_EMAILED
        assert not User.objects.filter(phone_number="+14155550123").exists()
        assert _collision_audits() == 1
        token = MagicLoginToken.objects.get(user=member, used=False)
        sent = fake_email_sender.send.call_args.kwargs
        assert sent["to"] == "sam@example.com"
        assert str(token.token) in sent["text"]

    def test_retry_within_cooldown_does_not_mint_another_link(
        self, api_client, official_event, fake_email_sender
    ):
        member = _member()

        post(api_client, official_event)
        response = post(api_client, official_event)

        assert first_code(response) == Code.Event.SIGN_IN_LINK_EMAILED
        fake_email_sender.send.assert_called_once()
        assert MagicLoginToken.objects.filter(user=member).count() == 1

    def test_failed_send_falls_back_to_generic(self, api_client, official_event, fake_email_sender):
        _member()
        fake_email_sender.send.return_value = SendResult(success=False, error="down")

        response = post(api_client, official_event)

        assert first_code(response) == Code.Event.RSVP_COULD_NOT_BE_CREATED

    def test_falls_back_to_generic_past_the_per_account_cap(
        self, api_client, official_event, fake_email_sender
    ):
        _member()

        codes = [first_code(post(api_client, official_event)) for _ in range(4)]

        assert codes == [Code.Event.SIGN_IN_LINK_EMAILED] * 3 + [
            Code.Event.RSVP_COULD_NOT_BE_CREATED
        ]
        assert _collision_audits() == 4


@pytest.mark.django_db
class TestNonMemberEmailCollision:
    def test_emails_the_owner_a_working_manage_link(
        self, api_client, official_event, fake_email_sender
    ):
        owner = make_public_rsvper("+14155550999", "sam@example.com")

        response = post(api_client, official_event)

        assert response.status_code == 409
        assert first_code(response) == Code.Event.RSVP_LINK_EMAILED
        token = PublicRsvpToken.objects.get(user=owner)
        sent = fake_email_sender.send.call_args.kwargs
        assert sent["to"] == "sam@example.com"
        assert token.token in sent["text"]
        assert not EventRSVP.objects.exists()
        assert _collision_audits() == 1

    def test_retry_gets_the_same_guidance_without_resending(
        self, api_client, official_event, fake_email_sender
    ):
        make_public_rsvper("+14155550999", "sam@example.com")

        first = post(api_client, official_event)
        second = post(api_client, official_event)

        assert first_code(first) == first_code(second) == Code.Event.RSVP_LINK_EMAILED
        fake_email_sender.send.assert_called_once()

    def test_known_phone_keeps_the_generic_code(
        self, api_client, official_event, fake_email_sender
    ):
        make_public_rsvper("+14155550123", "phone@example.com")
        make_public_rsvper("+14155550999", "sam@example.com")

        response = post(api_client, official_event)

        assert first_code(response) == Code.Event.RSVP_COULD_NOT_BE_CREATED
        fake_email_sender.send.assert_not_called()
