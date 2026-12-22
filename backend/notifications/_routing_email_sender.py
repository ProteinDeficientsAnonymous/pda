"""Route sends by recipient: placeholder → refused, test-domain → log_only, otherwise → provider."""

from notifications.email_types import (
    PLACEHOLDER_EMAIL_DOMAIN,
    TEST_EMAIL_DOMAIN,
    BatchSendResult,
    EmailSender,
    SendResult,
)


def is_log_only_test_recipient(to: str) -> bool:
    return to.strip().lower().endswith(f"@{TEST_EMAIL_DOMAIN}")


def _is_placeholder(to: str) -> bool:
    return to.strip().lower().endswith(f"@{PLACEHOLDER_EMAIL_DOMAIN}")


class RoutingEmailSender:
    """Per-recipient router: seeded test addresses never hit the real provider."""

    def __init__(self, provider: EmailSender, log_only: EmailSender) -> None:
        self.provider = provider
        self.log_only = log_only

    def send(self, to: str, subject: str, html: str, text: str) -> SendResult:
        if _is_placeholder(to):
            return SendResult(success=False, error="placeholder address")
        if is_log_only_test_recipient(to):
            return self.log_only.send(to=to, subject=subject, html=html, text=text)
        return self.provider.send(to=to, subject=subject, html=html, text=text)

    def send_batch(
        self, recipients: list[str], subject: str, html: str, text: str
    ) -> BatchSendResult:
        sendable = [r for r in recipients if not _is_placeholder(r)]
        test = [r for r in sendable if is_log_only_test_recipient(r)]
        real = [r for r in sendable if not is_log_only_test_recipient(r)]
        result = BatchSendResult(failed=len(recipients) - len(sendable))
        if test:
            result = result + self.log_only.send_batch(test, subject, html, text)
        if real:
            result = result + self.provider.send_batch(real, subject, html, text)
        return result
