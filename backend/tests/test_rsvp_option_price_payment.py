import pytest
from community.models import EventRSVP, EventRsvpQuestion, RsvpQuestionType, RSVPStatus
from community.rsvps.payment import can_see_payment_details, unpaid_rsvps
from community.rsvps.waitlist import promote_from_waitlist
from community.validation import Code
from notifications.models import Notification
from users.models import MembershipStatus, User

from tests._asserts import assert_error_code
from tests._payment_helpers import create_eligible_event


@pytest.fixture
def priced_event(db, test_user):
    return create_eligible_event(created_by=test_user, price=None)


@pytest.fixture
def meal(priced_event):
    return EventRsvpQuestion.objects.create(
        event=priced_event,
        label="meal",
        field_type=RsvpQuestionType.SELECT,
        options=["burger", "just hanging out"],
        option_prices=[1200, 0],
        required=True,
    )


def _rsvp(api_client, headers, question, answer, **extra):
    return api_client.post(
        f"/api/community/events/{question.event_id}/rsvp/",
        {
            "status": RSVPStatus.ATTENDING,
            "questionnaire_responses": {str(question.id): answer},
            **extra,
        },
        content_type="application/json",
        **headers,
    )


def _waitlisted(event, question, phone, answer, cents):
    user = User.objects.create_user(
        phone_number=phone, membership_status=MembershipStatus.ACTIVE_MEMBER
    )
    return EventRSVP.objects.create(
        event=event,
        user=user,
        status=RSVPStatus.WAITLISTED,
        questionnaire_responses={
            str(question.id): {"label": "meal", "answer": answer, "price_cents": cents}
        },
    )


@pytest.mark.django_db
class TestOptionPricePaymentGate:
    @pytest.mark.parametrize("event_price", [None, "20"])
    def test_priced_pick_needs_payment(
        self, api_client, auth_headers, priced_event, meal, event_price
    ):
        priced_event.price = event_price
        priced_event.save(update_fields=["price"])

        response = _rsvp(api_client, auth_headers, meal, "burger")

        assert response.status_code == 400
        assert_error_code(response, Code.Event.PAYMENT_CONFIRMATION_REQUIRED)
        paid = _rsvp(api_client, auth_headers, meal, "burger", paid_confirmed=True)
        assert paid.status_code == 200

    @pytest.mark.parametrize("event_price", [None, "20"])
    def test_free_pick_skips_payment(
        self, api_client, auth_headers, priced_event, meal, event_price
    ):
        priced_event.price = event_price
        priced_event.save(update_fields=["price"])

        assert _rsvp(api_client, auth_headers, meal, "just hanging out").status_code == 200

    def test_switching_from_free_to_priced_needs_payment(self, api_client, auth_headers, meal):
        assert _rsvp(api_client, auth_headers, meal, "just hanging out").status_code == 200

        response = _rsvp(api_client, auth_headers, meal, "burger")

        assert_error_code(response, Code.Event.PAYMENT_CONFIRMATION_REQUIRED)

    def test_event_price_applies_once_options_are_unpriced(self, priced_event, meal):
        rsvp = _waitlisted(priced_event, meal, "+14155550131", "just hanging out", 0)
        meal.option_prices = []
        meal.save(update_fields=["option_prices"])
        priced_event.price = "20"

        assert unpaid_rsvps(priced_event, [rsvp]) == [rsvp]

    def test_answer_saved_before_pricing_uses_todays_price(self, priced_event, meal):
        rsvp = _waitlisted(priced_event, meal, "+14155550132", "burger", None)

        assert unpaid_rsvps(priced_event, [rsvp]) == [rsvp]

    def test_logged_out_visitors_see_payment_details(self, priced_event, meal):
        assert can_see_payment_details(priced_event, is_authed=False) is True

    def test_promotion_asks_only_priced_picks_to_pay(self, priced_event, meal):
        priced_event.max_attendees = 2
        priced_event.save(update_fields=["max_attendees"])
        owes = _waitlisted(priced_event, meal, "+14155550133", "burger", 1200)
        free = _waitlisted(priced_event, meal, "+14155550134", "just hanging out", 0)

        promote_from_waitlist(priced_event)

        assert "until you pay" in Notification.objects.get(recipient=owes.user).message
        assert "until you pay" not in Notification.objects.get(recipient=free.user).message
