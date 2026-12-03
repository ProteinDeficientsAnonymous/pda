import json
import uuid
from datetime import timedelta

import pytest
from community.models import IdeaWall, Recap, SuggestionQuestion
from community.validation import Code
from django.db import IntegrityError, transaction
from django.utils import timezone
from users.permissions import PermissionKey

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for
from tests._users import make_user

URL = "/api/community/suggestions/admin/recaps/"
ITEMS = [{"text": "move it to saturdays", "status": "trying"}]


@pytest.fixture
def headers():
    return auth_headers_for(make_user(PermissionKey.MANAGE_SUGGESTIONS))


def closed_wall(**fields) -> IdeaWall:
    return IdeaWall.objects.create(
        prompt="p", closes_at=timezone.now() - timedelta(minutes=1), **fields
    )


def put(client, headers, **payload):
    payload.setdefault("items", ITEMS)
    return client.put(URL, data=json.dumps(payload), content_type="application/json", **headers)


@pytest.mark.django_db
class TestConstraint:
    def test_rejects_both_and_neither(self):
        question = SuggestionQuestion.objects.create(text="q")
        for fields in ({}, {"question": question, "wall": closed_wall()}):
            with pytest.raises(IntegrityError), transaction.atomic():
                Recap.objects.create(**fields)


@pytest.mark.django_db
class TestUpsert:
    def test_wall_recap_when_closed(self, api_client, headers):
        wall = closed_wall()
        resp = put(api_client, headers, wall_id=str(wall.id), intro="thanks all")
        assert resp.status_code == 200
        body = resp.json()
        assert (body["wall_id"], body["question_id"], body["question_text"]) == (
            str(wall.id),
            None,
            None,
        )
        assert Recap.objects.get().wall_id == wall.id

    def test_open_wall_400(self, api_client, headers):
        wall = IdeaWall.objects.create(prompt="p")
        resp = put(api_client, headers, wall_id=str(wall.id))
        assert_error_code(resp, Code.IdeaWall.RECAP_WALL_OPEN)

    def test_unknown_wall_404(self, api_client, headers):
        assert put(api_client, headers, wall_id=str(uuid.uuid4())).status_code == 404

    def test_needs_exactly_one_target(self, api_client, headers):
        question = SuggestionQuestion.objects.create(text="q", closes_at=timezone.now())
        both = {"wall_id": str(closed_wall().id), "question_id": str(question.id)}
        for payload in (both, {}):
            resp = put(api_client, headers, **payload)
            assert_error_code(resp, Code.Suggestion.RECAP_TARGET_REQUIRED)


@pytest.mark.django_db
class TestReads:
    def detail(self, client, wall, user):
        url = f"/api/community/suggestions/walls/{wall.id}/"
        return client.get(url, **auth_headers_for(user))

    def test_invitee_sees_recap_once_closed(self, api_client, headers):
        member = make_user()
        wall = closed_wall()
        wall.invited_users.add(member)
        put(api_client, headers, wall_id=str(wall.id), intro="thanks all")
        assert self.detail(api_client, wall, member).json()["recap"]["intro"] == "thanks all"

    def test_reopened_wall_hides_recap(self, api_client, headers):
        member = make_user()
        wall = closed_wall()
        wall.invited_users.add(member)
        put(api_client, headers, wall_id=str(wall.id))
        wall.closes_at = None
        wall.save()
        assert self.detail(api_client, wall, member).json()["recap"] is None

    def test_outsider_cannot_read_recap(self, api_client, headers):
        wall = closed_wall()
        put(api_client, headers, wall_id=str(wall.id))
        assert self.detail(api_client, wall, make_user()).status_code == 404

    def test_admin_row_carries_recap(self, api_client, headers):
        wall = closed_wall()
        put(api_client, headers, wall_id=str(wall.id))
        rows = api_client.get("/api/community/suggestions/admin/walls/", **headers).json()
        assert rows[0]["recap"]["items"] == ITEMS
