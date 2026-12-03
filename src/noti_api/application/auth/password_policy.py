from noti_api.application.auth.errors import WeakPasswordError
from noti_api.application.users.normalization import normalize_user_identifier

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

COMMON_WEAK_PASSWORDS = frozenset(
    {
        "00000000",
        "11111111",
        "12345678",
        "123456789",
        "1234567890",
        "87654321",
        "987654321",
        "abc12345",
        "admin123",
        "admin1234",
        "changeme",
        "contrasena",
        "iloveyou",
        "letmein1",
        "passw0rd",
        "password",
        "password1",
        "password123",
        "qwerty123",
        "qwertyuiop",
        "welcome1",
    }
)


def validate_password_policy(
    password: str,
    *,
    username: str,
    email: str,
) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise WeakPasswordError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters long"
        )

    if len(password) > MAX_PASSWORD_LENGTH:
        raise WeakPasswordError(
            f"Password must be at most {MAX_PASSWORD_LENGTH} characters long"
        )

    if not password.strip():
        raise WeakPasswordError("Password cannot contain only whitespace")

    if len(set(password)) == 1:
        raise WeakPasswordError(
            "Password cannot consist of a single repeated character"
        )

    normalized_password = normalize_user_identifier(password)
    if normalized_password in COMMON_WEAK_PASSWORDS:
        raise WeakPasswordError("Password is too common")

    normalized_username = normalize_user_identifier(username)
    if len(normalized_username) >= 4 and normalized_username in normalized_password:
        raise WeakPasswordError("Password must not contain your username")

    normalized_email = normalize_user_identifier(email)
    email_local_part = normalized_email.split("@", 1)[0]
    if len(email_local_part) >= 4 and email_local_part in normalized_password:
        raise WeakPasswordError("Password must not contain your email address")
