"""Tests for the magic-login email helper."""

import re
from unittest.mock import MagicMock

import pytest
from notifications._console_sender import ConsoleSender
from notifications.email_helpers import (
    MAGIC_LOGIN_EMAIL,
    LoginLinkEmail,
    send_magic_login_email,
)
from notifications.email_sender import SendResult, validate_recipient


@pytest.mark.django_db
class TestSendMagicLoginEmail:
    def test_renders_and_sends_with_display_name(self):
        sender = MagicMock()
        sender.send.return_value = SendResult(success=True, provider_message_id="m1")

        result = send_magic_login_email(
            sender=sender,
            to="user@example.com",
            display_name="Sam",
            magic_link_url="https://pda.test/magic/abc",
        )

        assert result.success is True
        sender.send.assert_called_once()
        call_kwargs = sender.send.call_args.kwargs
        assert call_kwargs["to"] == "user@example.com"
        assert "sam" in call_kwargs["text"].lower()
        assert "https://pda.test/magic/abc" in call_kwargs["text"]
        assert "https://pda.test/magic/abc" in call_kwargs["html"]

    def test_does_not_include_phone_number(self):
        """PII guard — the email body must not echo a phone number."""
        sender = MagicMock()
        sender.send.return_value = SendResult(success=True)

        send_magic_login_email(
            sender=sender,
            to="user@example.com",
            display_name="Sam",
            magic_link_url="https://pda.test/magic/abc",
        )
        call_kwargs = sender.send.call_args.kwargs
        # No phone-number-shaped substring (+1 followed by 10 digits).
        assert re.search(r"\+1\d{10}", call_kwargs["text"]) is None
        assert re.search(r"\+1\d{10}", call_kwargs["html"]) is None

    def test_handles_blank_display_name(self):
        sender = MagicMock()
        sender.send.return_value = SendResult(success=True)

        send_magic_login_email(
            sender=sender,
            to="user@example.com",
            display_name="",
            magic_link_url="https://pda.test/magic/abc",
        )
        sender.send.assert_called_once()

    def test_subject_is_lowercase_friendly(self):
        sender = MagicMock()
        sender.send.return_value = SendResult(success=True)

        send_magic_login_email(
            sender=sender,
            to="user@example.com",
            display_name="Sam",
            magic_link_url="https://pda.test/magic/abc",
        )
        subject = sender.send.call_args.kwargs["subject"]
        # All lowercase per project ui-copy-tone rule
        assert subject == subject.lower()
        # Mentions login / pda
        assert "login" in subject or "log in" in subject

    @pytest.mark.parametrize(
        "email",
        [MAGIC_LOGIN_EMAIL, LoginLinkEmail("login_reminder", "s")],
        ids=["magic_login", "login_reminder"],
    )
    def test_includes_save_password_note(self, email):
        sender = MagicMock()
        sender.send.return_value = SendResult(success=True)

        send_magic_login_email(
            sender=sender,
            to="user@example.com",
            display_name="Sam",
            magic_link_url="https://pda.test/magic/abc",
            email=email,
        )
        call_kwargs = sender.send.call_args.kwargs
        for body in (call_kwargs["text"], call_kwargs["html"]):
            assert "save your password" in body
            assert "every email counts" in body
            assert "don't hesitate" in body

    @pytest.mark.parametrize(
        "email",
        [MAGIC_LOGIN_EMAIL, LoginLinkEmail("login_reminder", "s")],
        ids=["magic_login", "login_reminder"],
    )
    def test_says_link_works_once(self, email):
        sender = MagicMock()
        sender.send.return_value = SendResult(success=True)

        send_magic_login_email(
            sender=sender,
            to="user@example.com",
            display_name="Sam",
            magic_link_url="https://pda.test/magic/abc",
            email=email,
        )
        call_kwargs = sender.send.call_args.kwargs
        for body in (call_kwargs["text"], call_kwargs["html"]):
            assert "works one time only" in body
            assert "older links stop working" in body

    def test_rejects_recipient_with_newline(self):
        """Header-injection guard — newlines in the recipient must be rejected.

        Validation lives at the EmailSender boundary, so it applies to every
        concrete sender; the real ConsoleSender must refuse to send (no log,
        no provider call) for a header-injection address.
        """
        sender = ConsoleSender()
        with pytest.raises(ValueError, match="invalid recipient"):
            sender.send(
                to="user@example.com\nbcc: attacker@evil.test",
                subject="s",
                html="<p>h</p>",
                text="t",
            )

    def test_rejects_malformed_recipient(self):
        with pytest.raises(ValueError, match="invalid recipient"):
            validate_recipient("not-an-email")
