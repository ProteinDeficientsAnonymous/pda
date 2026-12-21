import uuid

import pytest
from community.models import EventRSVP
from users.permissions import PermissionKey

from tests._mcp_payments_helpers import (
    add_guest,
    make_event,
    make_importer,
    make_user,
    verified_ids,
)
from tests._mcp_tool_helpers import run_tool, tool_error, tool_names

pytestmark = pytest.mark.django_db


@pytest.fixture
def importer(db):
    return make_importer()


@pytest.fixture
def event(test_user, importer):
    return make_event(test_user, co_host=importer)


def _args(event, *guests, **extra):
    entries = [
        {"user_id": str(g.pk), "reference": "cash app screenshot, sun dec 13"} for g in guests
    ]
    return {"event": str(event.pk), "manual": entries, **extra}


def _preview(user, event, *guests):
    return run_tool(user, "verify_cashapp_payments", **_args(event, *guests))


def test_tool_needs_import_payments(test_user, importer):
    assert "verify_cashapp_payments" not in tool_names(test_user)
    assert "verify_cashapp_payments" in tool_names(importer)


def test_preview_saves_nothing_and_shows_the_reference(importer, event):
    anva = add_guest(event, "Anva Kondakciu")
    preview = _preview(importer, event, anva)

    assert preview["manual_to_verify"][0]["name"] == "Anva Kondakciu"
    assert preview["manual_to_verify"][0]["reference"] == "cash app screenshot, sun dec 13"
    assert preview["confirm_token"]
    assert not verified_ids(event)


def test_confirmed_call_verifies_the_guest(importer, event):
    anva = add_guest(event, "Anva Kondakciu")
    token = _preview(importer, event, anva)["confirm_token"]

    result = run_tool(
        importer, "verify_cashapp_payments", **_args(event, anva, confirm_token=token)
    )

    assert result["verified_user_ids"] == [str(anva.pk)]
    assert verified_ids(event) == {str(anva.pk)}


def test_token_does_not_cover_a_different_guest(importer, event):
    anva, sam = add_guest(event, "Anva Kondakciu"), add_guest(event, "Sam Lee")
    token = _preview(importer, event, anva)["confirm_token"]

    error = tool_error(
        importer, "verify_cashapp_payments", **_args(event, sam, confirm_token=token)
    )

    assert "confirm_token" in error
    assert not verified_ids(event)


def test_non_guest_is_refused(importer, event):
    stranger = make_user(first_name="No", last_name="Rsvp")
    assert "isn't attending" in tool_error(
        importer, "verify_cashapp_payments", **_args(event, stranger)
    )


def test_already_verified_everyone_is_a_noop_error(importer, event):
    anva = add_guest(event, "Anva Kondakciu")
    token = _preview(importer, event, anva)["confirm_token"]
    run_tool(importer, "verify_cashapp_payments", **_args(event, anva, confirm_token=token))

    assert "already verified" in tool_error(
        importer, "verify_cashapp_payments", **_args(event, anva)
    )


def test_import_permission_alone_cannot_verify(test_user, event):
    import_only = make_user(PermissionKey.IMPORT_PAYMENTS)
    anva = add_guest(event, "Anva Kondakciu")
    assert (
        "perm" in tool_error(import_only, "verify_cashapp_payments", **_args(event, anva)).lower()
    )
    assert EventRSVP.objects.filter(event=event, payment_verified_at__isnull=False).count() == 0


def test_unknown_event_is_404(importer):
    error = tool_error(
        importer,
        "verify_cashapp_payments",
        event=str(uuid.uuid4()),
        manual=[{"user_id": str(uuid.uuid4()), "reference": "x"}],
    )
    assert "404" in error


def _fund_args(event, guest, **extra):
    entry = {"user_id": str(guest.pk), "reference": "fund", "fund_covered": True}
    return {"event": str(event.pk), "manual": [entry], **extra}


def test_fund_covered_verifies_and_marks_the_guest(test_user):
    admin = make_user(PermissionKey.IMPORT_PAYMENTS, PermissionKey.MANAGE_USERS)
    event = make_event(test_user, co_host=admin)
    anva = add_guest(event, "Anva Kondakciu")
    token = run_tool(admin, "verify_cashapp_payments", **_fund_args(event, anva))["confirm_token"]

    run_tool(admin, "verify_cashapp_payments", **_fund_args(event, anva, confirm_token=token))

    rsvp = EventRSVP.objects.get(event=event, user=anva)
    assert rsvp.payment_verified_at is not None
    assert rsvp.fund_covered_at is not None


def test_fund_covered_needs_manage_users(importer, event):
    anva = add_guest(event, "Anva Kondakciu")
    error = tool_error(importer, "verify_cashapp_payments", **_fund_args(event, anva))
    assert "perm" in error.lower()
    assert not verified_ids(event)


def test_fund_only_guest_who_is_already_verified_is_listed_and_marked(test_user):
    admin = make_user(PermissionKey.IMPORT_PAYMENTS, PermissionKey.MANAGE_USERS)
    event = make_event(test_user, co_host=admin)
    anva = add_guest(event, "Anva Kondakciu")
    token = _preview(admin, event, anva)["confirm_token"]
    run_tool(admin, "verify_cashapp_payments", **_args(event, anva, confirm_token=token))

    preview = run_tool(admin, "verify_cashapp_payments", **_fund_args(event, anva))
    assert preview["fund_covered_guests"] == [
        {"user_id": str(anva.pk), "name": "Anva Kondakciu", "already_verified": True}
    ]
    result = run_tool(
        admin,
        "verify_cashapp_payments",
        **_fund_args(event, anva, confirm_token=preview["confirm_token"]),
    )

    assert result["fund_covered"] == [{"user_id": str(anva.pk), "name": "Anva Kondakciu"}]
    assert result["event_verified_total"] is None
    assert EventRSVP.objects.get(event=event, user=anva).fund_covered_at is not None
