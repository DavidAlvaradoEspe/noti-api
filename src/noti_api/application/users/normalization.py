from unicodedata import normalize


def normalize_user_identifier(value: str) -> str:
    canonical = normalize("NFC", value)
    return normalize("NFC", canonical.casefold())
