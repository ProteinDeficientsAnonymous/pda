import pytest
from community.models import IdeaWall
from notifications.idea_wall_notifications import notify_wall_invitees
from notifications.models import Notification, NotificationType

from tests._auth import auth_headers_for
from tests._users import make_user


@pytest.fixture
def wall(db):
    return IdeaWall.objects.create(prompt="how should we plan the potluck?")


def invites(wall):
    return Notification.objects.filter(
        idea_wall=wall, notification_type=NotificationType.WALL_INVITE
    )


@pytest.mark.django_db
class TestNotifyWallInvitees:
    def test_notifies_each_new_user_once(self, wall):
        people = [make_user(), make_user()]
        notify_wall_invitees(wall, {p.id for p in people}, make_user())
        assert sorted(invites(wall).values_list("recipient_id", flat=True)) == sorted(
            p.id for p in people
        )
        assert invites(wall).first().message == (
            "you've been added to an idea wall: how should we plan the potluck?"
        )

    def test_skips_actor(self, wall):
        actor = make_user()
        notify_wall_invitees(wall, {actor.id}, actor)
        assert not invites(wall).exists()

    def test_skips_already_notified(self, wall):
        person = make_user()
        notify_wall_invitees(wall, {person.id}, make_user())
        notify_wall_invitees(wall, {person.id}, make_user())
        assert invites(wall).count() == 1

    def test_long_prompt_truncated(self, wall):
        wall.prompt = "x" * 300
        notify_wall_invitees(wall, {make_user().id}, make_user())
        message = invites(wall).get().message
        assert len(message) == 255
        assert message.endswith("…")

    def test_list_carries_idea_wall_id(self, api_client, wall):
        person = make_user()
        notify_wall_invitees(wall, {person.id}, make_user())
        body = api_client.get("/api/notifications/", **auth_headers_for(person)).json()
        assert body[0]["idea_wall_id"] == str(wall.id)
        assert body[0]["notification_type"] == "wall_invite"
