import json
from datetime import UTC, datetime

import pytest
from community.attendance.analytics import (
    EMPTY_MEMBER_STATS,
    is_compliant,
    is_pause_candidate,
    member_stats_by_user,
)
from community.management.commands._e2e_common import random_phone
from community.management.commands.e2e_seed import month_end
from community.models import (
    AttendanceStatus,
    Document,
    Event,
    EventRSVP,
    JoinRequest,
    PlanningYear,
    ReserveEntry,
    RSVPStatus,
    SuggestionQuestion,
    Survey,
)
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import Q
from ninja_jwt.tokens import RefreshToken
from users.models import PublicRsvpToken, User
from users.permissions import PermissionKey

from tests._auth import auth_headers_for


@pytest.mark.django_db
def test_e2e_seed_member(capsys):
    call_command("e2e_seed", "member")
    out = json.loads(capsys.readouterr().out)
    assert Event.objects.filter(id=out["event_id"]).exists()
    user = User.objects.get(phone_number=out["user_phone"])
    assert user.is_member is True
    assert user.has_seen_veganniversary is True
    assert user.check_password(out["user_password"])
    assert out["access_token"]


@pytest.mark.django_db
def test_e2e_seed_public_new(capsys):
    call_command("e2e_seed", "public-new")
    out = json.loads(capsys.readouterr().out)
    assert Event.objects.filter(id=out["event_id"]).exists()
    assert set(out.keys()) == {"event_id", "event_title", "event_location"}


@pytest.mark.django_db
def test_e2e_seed_public_returning(capsys):
    call_command("e2e_seed", "public-returning")
    out = json.loads(capsys.readouterr().out)
    user = User.objects.get(phone_number=out["user_phone"])
    assert EventRSVP.objects.filter(event_id=out["event_id"], user=user).exists()
    assert PublicRsvpToken.resolve_user(out["rsvp_token"]) == user


@pytest.mark.django_db
def test_e2e_seed_comments(capsys):
    call_command("e2e_seed", "comments")
    out = json.loads(capsys.readouterr().out)
    assert PublicRsvpToken.resolve_user(out["rsvp_token"]) is not None
    assert EventRSVP.objects.filter(event_id=out["event_id"]).exists()


@pytest.mark.django_db
def test_e2e_seed_my_rsvps(capsys):
    call_command("e2e_seed", "my-rsvps")
    out = json.loads(capsys.readouterr().out)
    assert PublicRsvpToken.resolve_user(out["rsvp_token"]) is not None


@pytest.mark.django_db
def test_e2e_seed_live_updates(capsys):
    call_command("e2e_seed", "live-updates")
    out = json.loads(capsys.readouterr().out)
    for key in ("user_a_phone", "user_a_password", "user_b_phone", "user_b_password"):
        assert out[key]
    user_a = User.objects.get(phone_number=out["user_a_phone"])
    assert user_a.is_member is True
    assert user_a.has_seen_veganniversary is True
    user_b = User.objects.get(phone_number=out["user_b_phone"])
    assert user_b.is_member is True
    assert EventRSVP.objects.filter(event_id=out["event_id"], user=user_b).exists()


@pytest.mark.django_db
def test_e2e_seed_member_screens_reserve_is_stable(capsys):
    call_command("e2e_seed", "member-screens")
    call_command("e2e_seed", "member-screens")

    entries = ReserveEntry.objects.all()
    assert entries.count() == 4
    assert {e.updated_at for e in entries} == {datetime(2026, 6, 1, 18, 0, tzinfo=UTC)}
    assert {e.occurred_on.year for e in entries} == {2025, 2026}


@pytest.mark.django_db
def test_e2e_seed_member_screens_fixed_copy(capsys):
    call_command("e2e_seed", "member-screens")
    out = json.loads(capsys.readouterr().out)
    seed = User.objects.get(phone_number="+17025550002")
    assert seed.first_name == "Seed"
    assert seed.last_name == "Member"
    assert seed.email == "member@pda.test"
    assert seed.bio == "vegan six years, big into potlucks and mutual aid."
    assert (seed.birthday_month, seed.birthday_day, seed.birthday_year) == (6, 15, 1990)
    assert seed.has_seen_veganniversary is True
    assert (seed.veganniversary_month, seed.veganniversary_day, seed.veganniversary_year) == (
        6,
        None,
        2020,
    )
    assert seed.guidelines_consent_at is not None
    jamie = User.objects.get(phone_number="+17025550003")
    assert jamie.first_name == "Jamie"
    assert jamie.last_name == "Okafor"
    assert jamie.email == "jamie@pda.test"
    assert (jamie.birthday_month, jamie.birthday_day, jamie.birthday_year) == (3, 2, 1991)
    assert out["jamie_id"] == str(jamie.id)
    ash = User.objects.get(phone_number="+17025550004")
    assert ash.first_name == "Ash"
    assert ash.last_name == "Smith"
    assert ash.email == "ash@example.com"
    assert ash.needs_onboarding is True
    assert "potluck" in out["digest_html"]
    assert "see the full calendar" in out["digest_html"]
    event = Event.objects.get(slug="potluck")
    assert event.title == "potluck"
    question = event.rsvp_questions.get()
    assert len(question.label) > 200
    assert question.required is True
    assert event.location == "the park"
    assert out["event_id"] == str(event.id)
    assert EventRSVP.objects.filter(event=event, user=seed).exists()
    guest = User.objects.get(phone_number="+17025550005")
    assert guest.first_name == "River"
    assert guest.is_member is False
    assert EventRSVP.objects.filter(event=event, user=guest).exists()
    assert out["guest_token"]
    questions = SuggestionQuestion.objects.all()
    assert questions.count() == 3
    assert questions.filter(closes_at__isnull=True).count() == 1
    assert [i.status for i in questions.get(recap__isnull=False).recap.items.all()] == [
        "thinking",
        "trying",
        "done",
    ]
    SuggestionQuestion.objects.create(text="unrelated question")
    call_command("e2e_seed", "member-screens")
    assert SuggestionQuestion.objects.count() == 4
    assert User.objects.filter(phone_number="+17025550002").count() == 1
    assert Event.objects.filter(slug="potluck").count() == 1


@pytest.mark.django_db
def test_e2e_seed_member_screens_host_admin_and_gates(capsys):
    call_command("e2e_seed", "member-screens")
    out = json.loads(capsys.readouterr().out)
    hike = Event.objects.get(slug="hike")
    assert out["hike_id"] == str(hike.id)
    picnic = Event.objects.get(slug="picnic")
    assert picnic.status == "cancelled"
    ada = User.objects.get(phone_number="+17025550006")
    assert ada.first_name == "Ada"
    assert ada.roles.filter(name="admin", is_default=True).exists()
    assert out["admin_phone"] == ada.phone_number
    remy = User.objects.get(phone_number="+17025550008")
    assert remy.needs_password_reset is True
    assert out["reset_phone"] == remy.phone_number
    casey = User.objects.get(phone_number="+17025550009")
    assert casey.guidelines_consent_at is None
    assert out["consent_phone"] == casey.phone_number
    survey = Survey.objects.get(slug="potluck-feedback")
    assert survey.created_at == datetime(2026, 6, 1, 18, 0, tzinfo=UTC)
    assert out["survey_id"] == str(survey.id)
    assert JoinRequest.objects.get(phone_number="+17025550007").submitted_at == datetime(
        2026, 6, 1, 18, 0, tzinfo=UTC
    )
    assert out["doc_id"] == str(Document.objects.get(title="house rules").id)
    call_command("e2e_seed", "member-screens")
    assert Event.objects.filter(slug="hike").count() == 1
    assert Event.objects.filter(slug="picnic").count() == 1


@pytest.mark.django_db
def test_e2e_seed_member_screens_fills_every_report_section(capsys, api_client):
    call_command("e2e_seed", "member-screens")
    out = json.loads(capsys.readouterr().out)
    seed = User.objects.get(phone_number=out["seed_phone"])
    report = api_client.get(
        f"/api/community/events/{out['hike_id']}/report/", **auth_headers_for(seed)
    ).json()
    counts = {k: v for k, v in report.items() if k.endswith("_count")}
    assert counts == {
        "attended_count": 1,
        "no_show_count": 1,
        "canceled_count": 1,
        "unmarked_going_count": 1,
        "unmarked_not_going_count": 1,
    }


def test_month_end_in_january_uses_prior_december():

    now = datetime(2026, 1, 4, 12, 0, tzinfo=UTC)
    assert month_end(now) == datetime(2026, 1, 31, 22, 0, tzinfo=UTC)
    assert month_end(now, months_ago=1) == datetime(2025, 12, 31, 22, 0, tzinfo=UTC)


@pytest.mark.django_db
def test_e2e_seed_member_screens_events_use_month_end(capsys, monkeypatch):
    frozen = datetime(2026, 10, 11, 15, 0, tzinfo=UTC)
    monkeypatch.setattr(
        "community.management.commands.e2e_seed.timezone.now",
        lambda: frozen,
    )
    call_command("e2e_seed", "member-screens")
    out = json.loads(capsys.readouterr().out)
    assert Event.objects.get(slug="potluck").start_datetime == datetime(
        2026, 10, 31, 22, 0, tzinfo=UTC
    )
    assert Event.objects.get(slug="hike").start_datetime == datetime(2026, 9, 30, 22, 0, tzinfo=UTC)
    assert Event.objects.get(slug="picnic").start_datetime == datetime(
        2026, 10, 31, 22, 0, tzinfo=UTC
    )
    assert out["calendar_date"] == "2026-10-31"
    assert "october 31" in out["digest_html"]


@pytest.mark.django_db
def test_e2e_seed_attendance_report_buckets_each_rsvp(capsys):
    call_command("e2e_seed", "attendance-report")
    out = json.loads(capsys.readouterr().out)
    event = Event.objects.get(id=out["event_id"])
    host = User.objects.get(id=RefreshToken(out["refresh_token"])["user_id"])
    assert event.created_by == host
    assert not host.roles.exists()
    marks = {r.user.full_name: (r.status, r.attendance) for r in event.rsvps.select_related("user")}
    assert marks == {
        out["attended_name"]: (RSVPStatus.ATTENDING, AttendanceStatus.ATTENDED),
        out["no_show_name"]: (RSVPStatus.ATTENDING, AttendanceStatus.DIDNT_GO),
        out["canceled_name"]: (RSVPStatus.CANT_GO, AttendanceStatus.UNKNOWN),
    }


@pytest.mark.django_db
def test_e2e_seed_attendance_analytics_compliant_and_at_risk(capsys):
    call_command("e2e_seed", "attendance-analytics")
    out = json.loads(capsys.readouterr().out)
    admin = User.objects.get(id=RefreshToken(out["refresh_token"])["user_id"])
    assert admin.has_permission(PermissionKey.MANAGE_EVENTS)
    assert admin.has_permission(PermissionKey.MANAGE_USERS)
    members = User.objects.filter(first_name__icontains=out["search"])
    by_user = member_stats_by_user(members)
    stats = {u.full_name.lower(): by_user.get(u.pk, EMPTY_MEMBER_STATS) for u in members}
    assert is_compliant(stats[out["compliant_name"]])
    assert is_pause_candidate(stats[out["at_risk_name"]])
    assert out["at_risk_name"] > out["compliant_name"]


@pytest.mark.django_db
def test_e2e_seed_waitlist_screens_is_rerunnable(capsys):
    call_command("e2e_seed", "waitlist-screens")
    capsys.readouterr()
    call_command("e2e_seed", "waitlist-screens")
    out = json.loads(capsys.readouterr().out)
    event = Event.objects.get(slug="supper")
    assert event.max_attendees == 1
    assert event.allow_plus_ones is True
    wren = User.objects.get(phone_number=out["wren_phone"])
    assert wren.check_password(out["password"])
    rsvp = EventRSVP.objects.get(event=event, user=wren)
    assert rsvp.status == RSVPStatus.WAITLISTED
    guest = PublicRsvpToken.resolve_user(out["guest_token"])
    assert guest is not None
    assert EventRSVP.objects.get(event=event, user=guest).status == RSVPStatus.WAITLISTED


@pytest.mark.django_db
def test_e2e_seed_member_screens_clears_waitlist_screens(capsys):
    call_command("e2e_seed", "waitlist-screens")
    call_command("e2e_seed", "member-screens")
    assert not Event.objects.filter(slug="supper").exists()


@pytest.mark.django_db
def test_e2e_seed_view_planner_has_only_view_planning(capsys):
    call_command("e2e_seed", "view-planner")
    out = json.loads(capsys.readouterr().out)
    planner = User.objects.get(id=RefreshToken(out["refresh_token"])["user_id"])
    perms = [p for role in planner.roles.all() for p in role.permissions]
    assert perms == [PermissionKey.VIEW_EVENT_PLANNING]
    assert PlanningYear.objects.exists()


@pytest.mark.django_db
def test_e2e_seed_view_planner_reuses_existing_year(capsys):
    PlanningYear.create_with_default_slots(2000)
    call_command("e2e_seed", "view-planner")
    assert list(PlanningYear.objects.values_list("year", flat=True)) == [2000]


@pytest.mark.django_db
def test_e2e_seed_unknown_scenario():
    with pytest.raises(CommandError):
        call_command("e2e_seed", "not-a-real-scenario")


@pytest.mark.django_db
def test_e2e_seed_event_feedback_link_loads_logged_out(api_client, capsys):
    call_command("e2e_seed", "event-feedback")
    call_command("e2e_seed", "event-feedback")
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert "/feedback#" in out["feedback_url"]
    token = out["feedback_url"].split("#", 1)[1]
    response = api_client.get("/api/community/event-feedback/", HTTP_X_FEEDBACK_TOKEN=token)
    assert response.status_code == 200
    body = response.json()
    assert body["event_title"] == out["event_title"]
    assert body["is_open"] is True
    assert body["already_responded"] is False
    assert [q["label"] for q in body["survey"]["questions"]] == [out["question_label"]]


@pytest.mark.django_db
def test_random_phone_skips_numbers_already_taken(monkeypatch):
    User.objects.create_user(phone_number="+12025550001", password="x")
    picks = iter([1, 2])
    monkeypatch.setattr(
        "community.management.commands._e2e_common.secrets.randbelow", lambda _n: next(picks)
    )
    assert random_phone() == "+12025550002"


@pytest.mark.django_db
@pytest.mark.parametrize("scenario", ["member-screens", "waitlist-screens"])
def test_e2e_seed_gives_every_account_an_email(scenario):
    call_command("e2e_seed", scenario)
    assert not User.objects.filter(Q(email__isnull=True) | Q(email="")).exists()
