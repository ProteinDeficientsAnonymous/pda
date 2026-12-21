import json
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from community.models import (
    Club,
    Event,
    EventFormat,
    EventSpeech,
    EventStatus,
    EventType,
    PageVisibility,
    SpeechTemplate,
)
from users.models import MembershipStatus
from users.permissions import PermissionKey

from tests._asserts import assert_error_code
from tests._auth import auth_headers_for
from tests._events import make_event
from tests._query_counts import assert_constant_queries
from tests._users import make_user

NY = ZoneInfo("America/New_York")


def _url(event: Event) -> str:
    return f"/api/community/events/{event.id}/speech/"


def _pm(text: str) -> str:
    return json.dumps(
        {
            "type": "doc",
            "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}],
        }
    )


def _blank_pm(key: str) -> str:
    return json.dumps(
        {
            "type": "doc",
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "speechBlank", "attrs": {"key": key}}],
                }
            ],
        }
    )


def _event(creator, *, event_format: str = EventFormat.WALK, days: int = 1, **kwargs) -> Event:
    defaults = {
        "title": "walk on the hudson",
        "event_type": EventType.OFFICIAL,
        "event_format": event_format,
        "start_datetime": datetime(2030, 5, 23, 18, 0, tzinfo=NY),
        "created_by": creator,
    }
    return make_event(**{**defaults, **kwargs})


@pytest.fixture
def maya(db):
    return make_user(first_name="maya", membership_status=MembershipStatus.ACTIVE_MEMBER)


@pytest.fixture
def sam(db):
    return make_user(first_name="sam", membership_status=MembershipStatus.ACTIVE_MEMBER)


@pytest.fixture
def walk(maya, sam):
    event = _event(maya, start_datetime=datetime(2030, 5, 20, 18, 0, tzinfo=NY))
    event.co_hosts.add(sam)
    return event


@pytest.mark.django_db
class TestGetSpeech:
    def test_unsaved_returns_prefill(self, api_client, maya, walk):
        template = SpeechTemplate.get()
        template.open_roles = ["greeter", "scribe"]
        template.shared_pm = _blank_pm("facilitators")
        template.save()
        _event(maya, title="walk on the hudson")
        _event(maya, title="community thing", event_type=EventType.COMMUNITY, event_format="")
        _event(maya, title="cancelled", status=EventStatus.CANCELLED)
        _event(maya, title="earlier", start_datetime=datetime(2030, 5, 10, 18, 0, tzinfo=NY))

        response = api_client.get(_url(walk), **auth_headers_for(maya))

        assert response.status_code == 200
        data = response.json()
        assert data["saved"] is False
        assert data["event_format"] == "walk"
        assert data["event_title"] == "walk on the hudson"
        assert data["html"] == ""
        assert data["updated_at"] is None
        assert data["updated_by_name"] is None
        assert data["values"]["facilitators"] == "maya and sam"
        assert data["values"]["open_roles"] == ["greeter", "scribe"]
        assert data["values"]["upcoming_events"] == ["5/23 walk on the hudson"]
        assert data["values"]["restaurant"] == ""

    def test_three_cohosts_use_three_cohosts_join_with_and(self, api_client, maya, sam, walk):
        zed = make_user(first_name="zed", membership_status=MembershipStatus.ACTIVE_MEMBER)
        walk.co_hosts.add(zed)
        data = api_client.get(_url(walk), **auth_headers_for(maya)).json()
        assert data["values"]["facilitators"] == "maya, sam and zed"

    def test_facilitators_use_first_names_only(self, api_client, maya, walk):
        walk.co_hosts.add(
            make_user(
                first_name="zed", last_name="Last", membership_status=MembershipStatus.ACTIVE_MEMBER
            )
        )
        data = api_client.get(_url(walk), **auth_headers_for(maya)).json()
        assert data["values"]["facilitators"] == "maya, sam and zed"

    def test_upcoming_excludes_the_event_itself(self, api_client, maya, walk):
        data = api_client.get(_url(walk), **auth_headers_for(maya)).json()
        assert data["values"]["upcoming_events"] == []

    @pytest.mark.parametrize(
        "visibility", [PageVisibility.MEMBERS_ONLY, PageVisibility.INVITE_ONLY]
    )
    def test_upcoming_skips_non_public_events(self, api_client, maya, walk, visibility):
        _event(maya, title="secret supper", visibility=visibility)
        data = api_client.get(_url(walk), **auth_headers_for(maya)).json()
        assert data["values"]["upcoming_events"] == []

    def test_restaurant_prefill_from_location(self, api_client, maya):
        event = _event(
            maya, event_format=EventFormat.RESTAURANT, location="Spicy Moon, 328 E 6th St"
        )
        data = api_client.get(_url(event), **auth_headers_for(maya)).json()
        assert data["values"]["restaurant"] == "Spicy Moon"

    def test_restaurant_prefill_when_format_unset(self, api_client, maya):
        event = _event(maya, event_format="", location="Spicy Moon, 328 E 6th St")
        data = api_client.get(_url(event), **auth_headers_for(maya)).json()
        assert data["values"]["restaurant"] == "Spicy Moon"

    def test_facilitators_prefill_is_viewer_independent(self, api_client, maya, walk):
        hidden = make_user(
            first_name="zed", last_name="Secret", membership_status=MembershipStatus.ACTIVE_MEMBER
        )
        hidden.hide_last_name = True
        hidden.save(update_fields=["hide_last_name"])
        walk.co_hosts.add(hidden)
        admin = make_user(PermissionKey.MANAGE_EVENTS, first_name="Ad", last_name="Min")
        walk.co_hosts.add(admin)
        for viewer in (admin, hidden):
            data = api_client.get(_url(walk), **auth_headers_for(viewer)).json()
            assert "Secret" not in data["values"]["facilitators"]
            assert "zed" in data["values"]["facilitators"]

    def test_saved_get_fills_never_saved_blanks_from_prefill(self, api_client, maya):
        event = _event(maya, location="Spicy Moon, 328 E 6th St")
        template = SpeechTemplate.get()
        template.restaurant_pm = _blank_pm("restaurant")
        template.save()
        put = api_client.put(
            _url(event),
            {"values": {"front_walker": "", "open_roles": []}},
            content_type="application/json",
            **auth_headers_for(maya),
        )
        assert put.status_code == 200
        Event.objects.filter(pk=event.pk).update(event_format=EventFormat.RESTAURANT)

        data = api_client.get(_url(event), **auth_headers_for(maya)).json()

        assert data["values"]["restaurant"] == "Spicy Moon"
        assert "Spicy Moon" in data["html"]
        assert data["values"]["open_roles"] == []
        assert data["values"]["front_walker"] == ""

    def test_walk_has_no_restaurant_prefill(self, api_client, maya):
        event = _event(maya, location="Spicy Moon, 328 E 6th St")
        data = api_client.get(_url(event), **auth_headers_for(maya)).json()
        assert data["values"]["restaurant"] == ""

    def test_non_cohost_member_forbidden(self, api_client, walk):
        outsider = make_user(
            first_name="out", last_name="Last", membership_status=MembershipStatus.ACTIVE_MEMBER
        )
        response = api_client.get(_url(walk), **auth_headers_for(outsider))
        assert response.status_code == 403
        assert_error_code(response, "speech.hosts_only")

    def test_manage_events_without_cohost_allowed(self, api_client, walk):
        admin = make_user(
            PermissionKey.MANAGE_EVENTS,
            first_name="Admin",
            membership_status=MembershipStatus.ACTIVE_MEMBER,
        )
        assert api_client.get(_url(walk), **auth_headers_for(admin)).status_code == 200

    def test_anonymous_unauthorized(self, api_client, walk):
        assert api_client.get(_url(walk)).status_code == 401

    def test_community_event_not_found(self, api_client, maya):
        event = _event(maya, event_type=EventType.COMMUNITY, event_format="")
        response = api_client.get(_url(event), **auth_headers_for(maya))
        assert response.status_code == 404
        assert_error_code(response, "speech.official_event_required")

    def test_deleted_event_not_found(self, api_client, maya, walk):
        Event.objects.filter(pk=walk.pk).update(status=EventStatus.DELETED)
        assert api_client.get(_url(walk), **auth_headers_for(maya)).status_code == 404

    def test_not_found_checked_before_permission(self, api_client):
        outsider = make_user(
            first_name="out", last_name="Last", membership_status=MembershipStatus.ACTIVE_MEMBER
        )
        community = _event(outsider, event_type=EventType.COMMUNITY, event_format="")
        other = make_user(
            first_name="other", last_name="Last", membership_status=MembershipStatus.ACTIVE_MEMBER
        )
        assert api_client.get(_url(community), **auth_headers_for(other)).status_code == 404

    def test_event_without_format_reports_none(self, api_client, maya):
        event = _event(maya, event_format="")
        data = api_client.get(_url(event), **auth_headers_for(maya)).json()
        assert data["event_format"] is None

    def test_switched_to_community_is_404_but_row_kept(self, api_client, maya, walk):
        api_client.put(
            _url(walk),
            {"values": {"facilitators": "x"}},
            content_type="application/json",
            **auth_headers_for(maya),
        )
        Event.objects.filter(pk=walk.pk).update(event_type=EventType.COMMUNITY)
        assert api_client.get(_url(walk), **auth_headers_for(maya)).status_code == 404
        assert EventSpeech.objects.filter(event_id=walk.pk).exists()

    def test_query_count_is_constant(self, api_client, maya, walk):
        def grow(n: int) -> None:
            for i in range(n):
                walk.co_hosts.add(
                    make_user(
                        first_name=f"host{i}",
                        last_name="Last",
                        membership_status=MembershipStatus.ACTIVE_MEMBER,
                    )
                )
                _event(maya, title=f"later {i}")

        assert_constant_queries(api_client, _url(walk), grow, auth_headers_for(maya))


@pytest.mark.django_db
class TestPutSpeech:
    def _put(self, api_client, event, user, body):
        return api_client.put(
            _url(event), body, content_type="application/json", **auth_headers_for(user)
        )

    def test_put_then_get_is_saved_with_html(self, api_client, maya, walk):
        template = SpeechTemplate.get()
        template.shared_pm = _blank_pm("facilitators")
        template.save()

        put = self._put(api_client, walk, maya, {"values": {"facilitators": "maya and sam"}})
        assert put.status_code == 200
        assert "maya and sam" in put.json()["html"]

        data = api_client.get(_url(walk), **auth_headers_for(maya)).json()
        assert data["saved"] is True
        assert "maya and sam" in data["html"]
        assert data["values"]["facilitators"] == "maya and sam"
        assert data["updated_by_name"] == "maya"
        assert data["updated_at"] is not None

    def test_last_write_wins(self, api_client, maya, sam, walk):
        self._put(api_client, walk, maya, {"values": {"front_walker": "a"}})
        self._put(api_client, walk, sam, {"values": {"front_walker": "b"}})
        speech = EventSpeech.objects.get(event=walk)
        assert speech.values["front_walker"] == "b"
        assert speech.updated_by == sam

    def test_failed_save_does_not_change_format(self, api_client, maya, walk, monkeypatch):
        def boom(*args, **kwargs):
            raise RuntimeError("db down")

        monkeypatch.setattr(EventSpeech.objects, "update_or_create", boom)
        with pytest.raises(RuntimeError):
            self._put(api_client, walk, maya, {"event_format": "restaurant", "values": {}})
        walk.refresh_from_db()
        assert walk.event_format == EventFormat.WALK

    def test_non_cohost_forbidden(self, api_client, walk):
        outsider = make_user(
            first_name="out", last_name="Last", membership_status=MembershipStatus.ACTIVE_MEMBER
        )
        response = self._put(api_client, walk, outsider, {"values": {}})
        assert response.status_code == 403
        assert_error_code(response, "speech.hosts_only")

    def test_manage_events_without_cohost_allowed(self, api_client, walk):
        admin = make_user(
            PermissionKey.MANAGE_EVENTS,
            first_name="Admin",
            membership_status=MembershipStatus.ACTIVE_MEMBER,
        )
        assert self._put(api_client, walk, admin, {"values": {}}).status_code == 200

    def test_anonymous_unauthorized(self, api_client, walk):
        response = api_client.put(_url(walk), {"values": {}}, content_type="application/json")
        assert response.status_code == 401

    def test_community_event_not_found(self, api_client, maya):
        event = _event(maya, event_type=EventType.COMMUNITY, event_format="")
        assert self._put(api_client, event, maya, {"values": {}}).status_code == 404

    def test_missing_format_is_422(self, api_client, maya):
        event = _event(maya, event_format="")
        response = self._put(api_client, event, maya, {"values": {}})
        assert response.status_code == 422
        assert_error_code(response, "speech.format_required")

    def test_payload_format_is_saved_on_event(self, api_client, maya):
        event = _event(maya, event_format="")
        response = self._put(
            api_client, event, maya, {"event_format": "walk", "values": {"front_walker": "z"}}
        )
        assert response.status_code == 200
        assert response.json()["event_format"] == "walk"
        event.refresh_from_db()
        assert event.event_format == "walk"

    def test_invalid_format_is_422(self, api_client, maya, walk):
        response = self._put(api_client, walk, maya, {"event_format": "party", "values": {}})
        assert response.status_code == 422
        assert_error_code(response, "event.invalid_event_format")

    def test_bad_values_are_422(self, api_client, maya, walk):
        response = self._put(api_client, walk, maya, {"values": {"open_roles": "x"}})
        assert response.status_code == 422
        assert_error_code(response, "speech.invalid_values")
        assert not EventSpeech.objects.filter(event=walk).exists()

    def test_unknown_keys_are_dropped(self, api_client, maya, walk):
        self._put(api_client, walk, maya, {"values": {"front_walker": "a", "bogus": "b"}})
        assert "bogus" not in EventSpeech.objects.get(event=walk).values


@pytest.mark.django_db
class TestClubSpeech:
    @pytest.fixture
    def club_meetup(self, maya, sam):
        event = _event(maya, event_type=EventType.CLUB, event_format="", title="book club")
        event.co_hosts.add(sam)
        return event

    def test_host_gets_club_template_html(self, api_client, sam, club_meetup):
        template = SpeechTemplate.get()
        template.club_pm = _pm("welcome to the club")
        template.shared_pm = _pm("official only")
        template.save()

        response = api_client.get(_url(club_meetup), **auth_headers_for(sam))

        assert response.status_code == 200
        data = response.json()
        assert data["event_type"] == "club"
        assert data["event_title"] == "book club"
        assert "welcome to the club" in data["html"]
        assert "official only" not in data["html"]

    @pytest.mark.parametrize(
        ("club_name", "expected"), [("book club", "book club"), (None, "____")]
    )
    def test_fills_club_name(self, api_client, sam, club_meetup, club_name, expected):
        if club_name:
            club_meetup.club = Club.objects.create(name=club_name)
            club_meetup.save(update_fields=["club"])
        template = SpeechTemplate.get()
        template.club_pm = json.dumps(
            {
                "type": "doc",
                "content": [
                    {
                        "type": "paragraph",
                        "content": [
                            {"type": "text", "text": "welcome to "},
                            {
                                "type": "speechBlank",
                                "attrs": {"key": "club_name"},
                                "marks": [{"type": "bold"}],
                            },
                            {"type": "speechBlank", "attrs": {"key": "facilitators"}},
                        ],
                    }
                ],
            }
        )
        template.save()

        response = api_client.get(_url(club_meetup), **auth_headers_for(sam))

        assert response.status_code == 200
        assert f"welcome to <strong>{expected}</strong>____" in response.json()["html"]

    def test_non_host_forbidden(self, api_client, club_meetup):
        outsider = make_user(first_name="out", membership_status=MembershipStatus.ACTIVE_MEMBER)
        response = api_client.get(_url(club_meetup), **auth_headers_for(outsider))
        assert response.status_code == 403
        assert_error_code(response, "speech.hosts_only")

    def test_put_rejected(self, api_client, sam, club_meetup):
        response = api_client.put(
            _url(club_meetup),
            {"values": {}},
            content_type="application/json",
            **auth_headers_for(sam),
        )
        assert response.status_code == 404
        assert not EventSpeech.objects.filter(event=club_meetup).exists()
