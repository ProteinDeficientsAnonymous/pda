def normalize_email(raw: str) -> str:
    """Lowercase + strip an email."""
    return raw.strip().lower()
