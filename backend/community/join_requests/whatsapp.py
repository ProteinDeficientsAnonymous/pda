from community.models import WhatsAppGroupNumber


def whatsapp_group_phones(phones: set[str]) -> set[str]:
    """Subset of phones on the whatsapp-only list (in the group, no site account yet)."""
    return set(
        WhatsAppGroupNumber.objects.filter(phone_number__in=phones).values_list(
            "phone_number", flat=True
        )
    )
