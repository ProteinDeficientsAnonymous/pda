from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from community.models import IdeaWall, WallNote, WallVote
from community.validation import Code
from django.utils import timezone
from users.permissions import PermissionKey
from users.roles import Role

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for
from tests._query_counts import assert_constant_queries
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


@pytest.mark.django_db
class TestDetail:
    def test_404_for_outsider_without_prompt(self, api_client, headers):
        wall = IdeaWall.objects.create(prompt="secret plans")
        response = api_client.get(detail_url(wall), **headers)
        assert_error_code(response, Code.IdeaWall.NOT_FOUND)
        assert response.status_code == 404
        assert b"secret plans" not in response.content

    def test_role_holder_can_read(self, api_client, member, headers):
        role = Role.objects.create(name="event planners")
        member.roles.add(role)
        wall = IdeaWall.objects.create(prompt="p")
        wall.invited_roles.add(role)
        assert api_client.get(detail_url(wall), **headers).status_code == 200

    def test_sorts_by_votes(self, api_client, member, headers):
        wall = wall_for(member)
        low, high = note(wall, votes=1), note(wall, votes=3)
        notes = api_client.get(detail_url(wall), **headers).json()["notes"]
        assert [n["id"] for n in notes] == [str(high.id), str(low.id)]
        assert [n["vote_count"] for n in notes] == [3, 1]

    def test_tie_break_is_day_then_id_not_time(self, api_client, member, headers):
        wall = wall_for(member)
        first, second = sorted([note(wall), note(wall)], key=lambda n: str(n.id))
        day = datetime(2026, 11, 30, 9, tzinfo=NY)
        WallNote.objects.filter(pk=first.pk).update(created_at=day)
        WallNote.objects.filter(pk=second.pk).update(created_at=day + timedelta(hours=5))
        notes = api_client.get(detail_url(wall), **headers).json()["notes"]
        assert [n["id"] for n in notes] == [str(first.id), str(second.id)]

    def test_anonymous_note_day_only_and_no_name(self, api_client, member, headers):
        wall = wall_for(member)
        note(wall, created_at=datetime(2026, 11, 30, 15, 42, tzinfo=NY))
        named = make_user(first_name="Jamie", last_name="Okafor")
        note(wall, author=named, created_at=datetime(2026, 11, 29, 15, 42, tzinfo=NY))
        anon, by_name = api_client.get(detail_url(wall), **headers).json()["notes"]
        assert anon["author_name"] is None
        assert datetime.fromisoformat(anon["created_at"]).astimezone(NY).hour == 0
        assert by_name["author_name"] == "Jamie Okafor"
        assert datetime.fromisoformat(by_name["created_at"]).astimezone(NY).minute == 42

    def test_voted_by_me(self, api_client, member, headers):
        wall = wall_for(member)
        mine, other = note(wall), note(wall)
        WallVote.objects.create(note=mine, user=member)
        notes = {n["id"]: n for n in api_client.get(detail_url(wall), **headers).json()["notes"]}
        assert notes[str(mine.id)]["voted_by_me"] is True
        assert notes[str(other.id)]["voted_by_me"] is False

    def test_hidden_note_absent_and_uncounted_for_member(self, api_client, member, headers):
        wall = wall_for(member)
        note(wall, body="hidden", hidden_at=timezone.now())
        body = api_client.get(detail_url(wall), **headers).json()
        assert body["notes"] == []
        assert body["note_count"] == 0
        assert body["can_manage"] is False

    def test_manager_sees_hidden_marked(self, api_client):
        manager = make_user(PermissionKey.MANAGE_SUGGESTIONS)
        wall = IdeaWall.objects.create(prompt="p")
        note(wall, hidden_at=timezone.now())
        body = api_client.get(detail_url(wall), **auth_headers_for(manager)).json()
        assert [n["hidden"] for n in body["notes"]] == [True]
        assert body["note_count"] == 0
        assert body["can_manage"] is True

    def test_whos_on_line(self, api_client, member, headers):
        wall = wall_for(member)
        member.first_name, member.last_name = "Sam", "Lee"
        member.save()
        wall.invited_roles.add(Role.objects.create(name="event planners"))
        body = api_client.get(detail_url(wall), **headers).json()
        assert body["invited_role_names"] == ["event planners"]
        assert body["invited_people"] == ["Sam Lee"]

    def test_constant_queries(self, api_client, member, headers):
        wall = wall_for(member)

        def grow(n):
            for _ in range(n):
                n_ = note(wall, author=make_user())
                WallVote.objects.create(note=n_, user=member)

        assert_constant_queries(api_client, detail_url(wall), grow, headers)
