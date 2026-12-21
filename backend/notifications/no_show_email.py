from dataclasses import dataclass

from django.template.loader import render_to_string

from notifications.email_sender import EmailSender, SendResult


@dataclass(frozen=True)
class NoShowMail:
    display_name: str
    event_title: str
    event_date: str | None
    calendar_url: str
    late_cancel: bool = False


def send_no_show_email(
    *,
    sender: EmailSender,
    to: str,
    mail: NoShowMail,
) -> SendResult:
    """Render and send the notice to a member who didn't go or cancelled late."""
    context = {
        "display_name": mail.display_name or "",
        "event_title": mail.event_title,
        "event_date": mail.event_date or "",
        "calendar_url": mail.calendar_url,
        "late_cancel": mail.late_cancel,
    }
    html = render_to_string("emails/no_show.html", context)
    text = render_to_string("emails/no_show.txt", context)
    return sender.send(
        to=to, subject=f"we missed you at {mail.event_title.lower()}", html=html, text=text
    )
