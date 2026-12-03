import uuid
from datetime import datetime

from django.conf import settings
from users.models import User
from users.roles import Role

from community.models import (
    IdeaWall,
    Recap,
    RecapItem,
    RecapItemStatus,
    SuggestionQuestion,
    WallNote,
    WallVote,
)

_OPEN_TEXT = "what would make our potlucks easier?"
_CLOSING_TEXT = "which new events should we try?"
_CLOSED_TEXT = "how can we welcome newcomers better?"
WALL_PROMPT = "how should we plan the spring potluck?"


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


def seed_screen_wall(viewer: User, others: list[User]) -> str:
    """return(str): id of a fixed open wall the viewer is on, with named and anonymous notes."""
    IdeaWall.objects.filter(prompt=WALL_PROMPT).delete()
    wall = IdeaWall.objects.create(
        prompt=WALL_PROMPT, closes_at=datetime(2099, 1, 4, 17, tzinfo=settings.COMMUNITY_TZ)
    )
    role, _ = Role.objects.get_or_create(name="event planners")
    wall.invited_roles.add(role)
    wall.invited_users.add(viewer, *others)
    notes = (
        ("a potluck in the park, with a shade tent", others[0], 3),
        ("label every dish with what's in it", None, 2),
        ("a sign-up sheet so we don't get five hummus", viewer, 1),
        ("start earlier so families can come", None, 0),
        ("a compost bin by the trash", others[0], 0),
    )
    voters = [viewer, *others]
    for day, (body, author, votes) in enumerate(notes, start=1):
        # note tilt is derived from the id, so random ids would shift the visual shot every run
        note_id = uuid.uuid5(uuid.NAMESPACE_URL, f"pda-e2e-wall-note-{day}")
        note = WallNote.objects.create(id=note_id, wall=wall, body=body, author=author)
        when = datetime(2026, 11, day, 12, tzinfo=settings.COMMUNITY_TZ)
        WallNote.objects.filter(pk=note.pk).update(created_at=when)
        for voter in voters[:votes]:
            WallVote.objects.create(note=note, user=voter)
    return str(wall.id)
