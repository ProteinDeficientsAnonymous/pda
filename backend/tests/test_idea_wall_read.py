from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest
from community.models import IdeaWall, WallNote, WallVote
from django.utils import timezone

from tests._auth import auth_headers_for
from tests._users import make_user

LIST_URL = "/api/community/suggestions/walls/"
NY = ZoneInfo("America/New_York")


def detail_url(wall: IdeaWall) -> str:
    return f"{LIST_URL}{wall.id}/"


def wall_for(user, prompt="how should we plan the potluck?", **fields) -> IdeaWall:
    wall = IdeaWall.objects.create(prompt=prompt, **fields)
    wall.invited_users.add(user)
    return wall


def note(wall, body="b", *, created_at=None, votes=0, **fields) -> WallNote:
    n = WallNote.objects.create(wall=wall, body=body, **fields)
    if created_at is not None:
        WallNote.objects.filter(pk=n.pk).update(created_at=created_at)
    for _ in range(votes):
        WallVote.objects.create(note=n, user=make_user())
    return n


@pytest.fixture
def member():
    return make_user()


@pytest.fixture
def headers(member):
    return auth_headers_for(member)


@pytest.mark.django_db
class TestList:
    def test_unauthenticated_is_401(self, api_client):
        assert api_client.get(LIST_URL).status_code == 401

    def test_only_accessible_walls(self, api_client, member, headers):
        mine = wall_for(member)
        IdeaWall.objects.create(prompt="secret")
        body = api_client.get(LIST_URL, **headers).json()
        assert [w["id"] for w in body] == [str(mine.id)]

    def test_open_before_closed(self, api_client, member, headers):
        closed = wall_for(member, closes_at=timezone.now() - timedelta(days=1))
        open_wall = wall_for(member)
        body = api_client.get(LIST_URL, **headers).json()
        assert [w["id"] for w in body] == [str(open_wall.id), str(closed.id)]
        assert [w["is_open"] for w in body] == [True, False]

    def test_empty_for_outsider(self, api_client, headers):
        IdeaWall.objects.create(prompt="secret")
        response = api_client.get(LIST_URL, **headers)
        assert response.status_code == 200
        assert response.json() == []

    def test_note_count_skips_hidden(self, api_client, member, headers):
        wall = wall_for(member)
        note(wall)
        note(wall, hidden_at=timezone.now())
        assert api_client.get(LIST_URL, **headers).json()[0]["note_count"] == 1
