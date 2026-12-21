from datetime import datetime

from django.conf import settings

from community.models import Recap, RecapItem, RecapItemStatus, SuggestionQuestion

_OPEN_TEXT = "what would make our potlucks easier?"
_CLOSING_TEXT = "which new events should we try?"
_CLOSED_TEXT = "how can we welcome newcomers better?"


def seed_suggestion_questions() -> None:
    SuggestionQuestion.objects.filter(text__in=(_OPEN_TEXT, _CLOSING_TEXT, _CLOSED_TEXT)).delete()
    SuggestionQuestion.objects.create(text=_OPEN_TEXT)
    SuggestionQuestion.objects.create(
        text=_CLOSING_TEXT,
        closes_at=datetime(2099, 12, 15, 17, tzinfo=settings.COMMUNITY_TZ),
    )
    closed = SuggestionQuestion.objects.create(
        text=_CLOSED_TEXT,
        closes_at=datetime(2026, 1, 1, tzinfo=settings.COMMUNITY_TZ),
    )
    recap = Recap.objects.create(
        question=closed,
        intro="thank you all. here is what we heard and where it stands.",
        posted_at=datetime(2026, 1, 5, 12, tzinfo=settings.COMMUNITY_TZ),
    )
    items = (
        ("a buddy for first-timers", RecapItemStatus.THINKING),
        ("name tags at every event", RecapItemStatus.TRYING),
        ("a welcome message in the group chat", RecapItemStatus.DONE),
    )
    for order, (text, status) in enumerate(items):
        RecapItem.objects.create(recap=recap, text=text, status=status, display_order=order)
