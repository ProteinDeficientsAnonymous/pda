from unittest.mock import MagicMock

import pytest
from notifications.planning_email import (
    AvailabilityEmailDetails,
    AvailabilityEmailVariant,
    PlanningEmailDetails,
    PlanningEmailVariant,
    describe_slots,
    send_availability_email,
    send_planning_email,
)


@pytest.mark.parametrize(
    ("labels", "expected"),
    [
        (("march",), "march"),
        (("march", "april"), "march and april"),
        (("march", "april", "may"), "march, april and may"),
        (("march", "april", "may", "june"), "4 slots"),
    ],
)
def test_describe_slots(labels, expected):
    assert describe_slots(labels) == expected


def _send(
    labels: tuple[str, ...], variant=PlanningEmailVariant.PROPOSED, teammates: tuple[str, ...] = ()
) -> dict:
    sender = MagicMock()
    details = PlanningEmailDetails(
        to="p@example.com",
        display_name="Sam",
        slot_labels=labels,
        planning_url="https://pda.test/admin/planning",
        variant=variant,
        teammates=teammates,
    )
    send_planning_email(sender=sender, details=details)
    return sender.send.call_args.kwargs


def test_one_slot_names_it_without_a_list():
    sent = _send(("March",))
    assert sent["subject"] == "can you plan march?"
    assert "any chance you could plan march? 🌱" in sent["text"]
    assert "<li>" not in sent["html"]
    assert "🌱\n\ntap below" in sent["text"]


def test_several_slots_go_in_one_email_listing_each():
    sent = _send(("March", "April", "May", "June"), PlanningEmailVariant.REMINDER)
    assert sent["subject"] == "still need an answer: can you plan 4 slots?"
    assert "just checking in — any chance you could plan 4 slots?" in sent["text"]
    for label in ("march", "april", "may", "june"):
        assert f"- {label}" in sent["text"]
        assert f"<li>{label}</li>" in sent["html"]
    assert "- june\n\ntap below" in sent["text"]


def test_confirmed_tells_them_they_are_in():
    sent = _send(("March",), PlanningEmailVariant.CONFIRMED)
    assert sent["subject"] == "you're planning march 🌱"
    assert "you're down to plan march 🌱" in sent["text"]
    assert "see your events" in sent["html"]


def _send_availability(variant: AvailabilityEmailVariant) -> dict:
    sender = MagicMock()
    details = AvailabilityEmailDetails(
        to="p@example.com",
        display_name="Sam",
        year=2027,
        availability_url="https://pda.test/admin/planning?tab=availability",
        variant=variant,
    )
    send_availability_email(sender=sender, details=details)
    return sender.send.call_args.kwargs


def test_availability_reminder_nudges_for_the_year():
    sent = _send_availability(AvailabilityEmailVariant.REMINDER)
    assert sent["subject"] == "still need your 2027 planning availability"
    assert "hi sam —" in sent["text"]
    assert "we still need to know when you can plan events in 2027" in sent["text"]
    assert "https://pda.test/admin/planning?tab=availability" in sent["html"]


def test_teammates_are_named_when_there_are_any():
    sent = _send(("June anniversary",), PlanningEmailVariant.CONFIRMED, ("anuja patil", "jenny r"))
    assert "you're on a team with: anuja patil, jenny r" in sent["text"]
    assert "anuja patil, jenny r" in sent["html"]


def test_no_team_line_when_planning_solo():
    sent = _send(("March",), PlanningEmailVariant.CONFIRMED)
    assert "team" not in sent["text"]
    assert "team" not in sent["html"]
