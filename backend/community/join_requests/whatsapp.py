from users.models import User

from community.models import WhatsAppGroupNumber


def whatsapp_group_phones(phones: set[str]) -> set[str]:
    """Subset of phones known to be in the whatsapp group, with or without an account."""
    in_table = WhatsAppGroupNumber.objects.filter(phone_number__in=phones).values_list(
        "phone_number", flat=True
    )
    on_site = User.objects.filter(phone_number__in=phones, has_joined_whatsapp=True).values_list(
        "phone_number", flat=True
    )
    return set(in_table) | set(on_site)
