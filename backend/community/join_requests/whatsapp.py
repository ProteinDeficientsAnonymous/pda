from users.models import User

from community.join_requests.approval import applicant_user
from community.models import JoinRequest, WhatsAppGroupNumber
from community.validation import Code, raise_validation


def whatsapp_group_phones(phones: set[str]) -> set[str]:
    """Subset of phones on the whatsapp-only list (in the group, no site account yet)."""
    return set(
        WhatsAppGroupNumber.objects.filter(phone_number__in=phones).values_list(
            "phone_number", flat=True
        )
    )


def reject_if_in_whatsapp(join_request: JoinRequest) -> None:
    if whatsapp_group_phones({join_request.phone_number}):
        raise_validation(Code.JoinRequest.ALREADY_IN_WHATSAPP, status_code=409)


def require_in_whatsapp(join_request: JoinRequest) -> None:
    if not whatsapp_group_phones({join_request.phone_number}):
        raise_validation(Code.JoinRequest.NOT_IN_WHATSAPP, status_code=409)


def consume_group_number(join_request: JoinRequest) -> None:
    """Drop the applicant from the list; their account now carries the whatsapp flag."""
    deleted, _ = WhatsAppGroupNumber.objects.filter(phone_number=join_request.phone_number).delete()
    if deleted and (member := applicant_user(join_request)):
        User.objects.filter(pk=member.pk).update(has_joined_whatsapp=True)
