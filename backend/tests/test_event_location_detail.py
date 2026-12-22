import pytest
from community.models import Event
from django.utils import timezone

from tests._time import future_iso


@pytest.mark.django_db
class TestEventLocationDetail:
    def test_create_saves_location_detail(self, api_client, manage_events_headers):
        response = api_client.post(
            "/api/community/events/",
            {
                "title": "Potluck",
                "start_datetime": future_iso(days=14),
                "location": "18 Willow St, Brooklyn",
                "location_detail": "apt 4b",
            },
            content_type="application/json",
            **manage_events_headers,
        )
        assert response.status_code == 201
        assert response.json()["location_detail"] == "apt 4b"
        assert Event.objects.get(id=response.json()["id"]).location_detail == "apt 4b"

    def test_patch_updates_location_detail(self, api_client, manage_events_headers):
        event = Event.objects.create(title="Potluck", start_datetime=timezone.now())
        response = api_client.patch(
            f"/api/community/events/{event.id}/",
            {"location_detail": "3rd floor"},
            content_type="application/json",
            **manage_events_headers,
        )
        assert response.status_code == 200
        assert response.json()["location_detail"] == "3rd floor"

    def test_location_detail_too_long_rejected(self, api_client, manage_events_headers):
        response = api_client.post(
            "/api/community/events/",
            {
                "title": "Potluck",
                "start_datetime": future_iso(days=14),
                "location_detail": "x" * 101,
            },
            content_type="application/json",
            **manage_events_headers,
        )
        assert response.status_code == 422

    def test_location_detail_hidden_from_anonymous(self, api_client, auth_headers, test_user):
        event = Event.objects.create(
            title="Potluck",
            start_datetime=timezone.now(),
            location="18 Willow St",
            location_detail="apt 4b",
            created_by=test_user,
        )
        path = f"/api/community/events/{event.id}/"
        assert api_client.get(path).json()["location_detail"] == ""
        assert api_client.get(path, **auth_headers).json()["location_detail"] == "apt 4b"
