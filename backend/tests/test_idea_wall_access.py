from datetime import timedelta

import pytest
from community.models import IdeaWall
from community.suggestions.wall_access import wall_for_viewer, walls_visible_to
from community.validation import ValidationException
from django.utils import timezone
from users.permissions import PermissionKey
from users.roles import Role

from tests._users import make_user


def _role(name: str = "event planners") -> Role:
    return Role.objects.create(name=name)


@pytest.mark.django_db
class TestWallsVisibleTo:
    def test_invited_user_sees_wall(self):
        user = make_user()
        wall = IdeaWall.objects.create(prompt="p")
        wall.invited_users.add(user)
        assert list(walls_visible_to(user)) == [wall]

    def test_role_holder_sees_wall(self):
        user = make_user()
        role = _role()
        user.roles.add(role)
        wall = IdeaWall.objects.create(prompt="p")
        wall.invited_roles.add(role)
        assert list(walls_visible_to(user)) == [wall]

    def test_manager_sees_every_wall(self):
        walls = {IdeaWall.objects.create(prompt=p) for p in ("a", "b")}
        assert set(walls_visible_to(make_user(PermissionKey.MANAGE_SUGGESTIONS))) == walls

    def test_uninvited_member_sees_nothing(self):
        IdeaWall.objects.create(prompt="p").invited_roles.add(_role())
        assert list(walls_visible_to(make_user())) == []

    def test_leaving_role_drops_access(self):
        user = make_user()
        role = _role()
        user.roles.add(role)
        IdeaWall.objects.create(prompt="p").invited_roles.add(role)
        user.roles.remove(role)
        assert list(walls_visible_to(user)) == []

    def test_visible_to_is_distinct(self):
        user = make_user()
        roles = [_role("a"), _role("b")]
        user.roles.add(*roles)
        wall = IdeaWall.objects.create(prompt="p")
        wall.invited_users.add(user)
        wall.invited_roles.add(*roles)
        assert list(walls_visible_to(user)) == [wall]


@pytest.mark.django_db
class TestViewerLookups:
    def test_wall_for_viewer_404s_for_outsider(self):
        wall = IdeaWall.objects.create(prompt="p")
        with pytest.raises(ValidationException) as exc:
            wall_for_viewer(make_user(), wall.id)
        assert exc.value.status_code == 404
        assert exc.value.code == "idea_wall.not_found"

    def test_wall_for_viewer_returns_invited_wall(self):
        user = make_user()
        wall = IdeaWall.objects.create(prompt="p")
        wall.invited_users.add(user)
        assert wall_for_viewer(user, wall.id) == wall


@pytest.mark.django_db
class TestModels:
    def test_open_queryset_and_is_open(self):
        now = timezone.now()
        open_wall = IdeaWall.objects.create(prompt="o", closes_at=now + timedelta(days=1))
        closed = IdeaWall.objects.create(prompt="c", closes_at=now)
        assert open_wall.is_open(now)
        assert not closed.is_open(now)
        assert list(IdeaWall.objects.open(now)) == [open_wall]
