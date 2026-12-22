from unittest.mock import patch

import pytest
from community.models import EventRSVP, RSVPStatus
from community.validation import Code
from django.utils import timezone
from users.models import MembershipStatus, PublicRsvpToken

from tests._public_rsvp_helpers import first_code, make_official_event, make_public_rsvper, post
from tests._users import make_user

PHONE = "+14155550123"
ANSWERS = {"q1": {"label": "allergies?", "answer": "peanuts"}}


@pytest.fixture
def official_event(db):
    return make_official_event(location="123 Vegan Way")


def _rsvper(email="real@example.com"):
    return make_public_rsvper(PHONE, email, name="Real Owner")


def _archived():
    return make_user(
        phone_number=PHONE,
        email="real@example.com",
        archived_at=timezone.now(),
        status_before_archive=MembershipStatus.ACTIVE_MEMBER,
    )


def _going(event, user):
    return EventRSVP.objects.create(
        event=event,
        user=user,
        status=RSVPStatus.ATTENDING,
        questionnaire_responses=ANSWERS,
    )


@pytest.mark.django_db
class TestEmailOnFile:
    @pytest.mark.parametrize("make_owner", [_rsvper, _archived], ids=["rsvper", "archived"])
    def test_submit_is_refused_and_emails_the_owner_a_link(
        self, api_client, official_event, fake_email_sender, make_owner
    ):
        owner = make_owner()
        rsvp = _going(official_event, owner)

        response = post(
            api_client, official_event, email="other@example.com", status=RSVPStatus.CANT_GO
        )

        assert response.status_code == 409
        assert first_code(response) == Code.Event.RSVP_LINK_EMAILED
        assert "Real Owner" not in response.content.decode()
        rsvp.refresh_from_db()
        assert rsvp.status == RSVPStatus.ATTENDING
        fake_email_sender.send.assert_called_once()
        sent = fake_email_sender.send.call_args.kwargs
        assert sent["to"] == "real@example.com"
        assert PublicRsvpToken.objects.get(user=owner).token in sent["text"]

    def test_repeat_submits_email_once(self, api_client, official_event, fake_email_sender):
        _rsvper()

        codes = [first_code(post(api_client, official_event)) for _ in range(2)]

        assert codes == [Code.Event.RSVP_LINK_EMAILED] * 2
        fake_email_sender.send.assert_called_once()

    def test_an_account_created_mid_submit_is_refused(
        self, api_client, official_event, fake_email_sender
    ):
        _rsvper(email="sam@example.com")

        with patch("community.rsvps.public_submit._refuse_phone_with_email"):
            response = post(api_client, official_event)

        assert response.status_code == 409
        assert first_code(response) == Code.Event.RSVP_LINK_EMAILED
        assert not EventRSVP.objects.exists()


@pytest.mark.django_db
class TestNoEmailOnFile:
    def test_submit_works_but_shows_only_the_visitor_view(
        self, api_client, official_event, fake_email_sender
    ):
        owner = _rsvper(email="")
        rsvp = _going(official_event, owner)

        response = post(api_client, official_event, status=RSVPStatus.MAYBE)

        assert response.status_code == 200
        body = response.json()
        assert body["rsvp"]["status"] == RSVPStatus.MAYBE
        assert body["rsvp_token"] == ""
        assert body["event"]["guests"] == []
        assert body["event"]["my_questionnaire_responses"] == {}
        assert body["event"]["location"] == ""
        rsvp.refresh_from_db()
        assert rsvp.status == RSVPStatus.MAYBE
