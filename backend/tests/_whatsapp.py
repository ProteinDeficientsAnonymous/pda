from community.models import JoinRequest, JoinRequestEvent, WhatsAppGroupNumber


def list_in_whatsapp(join_request: JoinRequest, event: str = JoinRequestEvent.APPROVE) -> None:
    """Put the applicant on the whatsapp-only list so approving them from pending is allowed."""
    if event == JoinRequestEvent.APPROVE:
        WhatsAppGroupNumber.objects.get_or_create(phone_number=join_request.phone_number)
