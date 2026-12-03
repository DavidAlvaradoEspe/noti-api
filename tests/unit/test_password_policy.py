import pytest

from noti_api.application.auth.errors import WeakPasswordError
from noti_api.application.auth.password_policy import validate_password_policy


@pytest.mark.parametrize(
    "password",
    [
        "short1",
        "x" * 129,
        "        ",
        "aaaaaaaa",
        "Password123",
        "12345678",
        "my-Ana_User-secret",
        "secret-ANA.PEREZ-key",
    ],
)
def test_validate_password_policy_rejects_weak_passwords(password: str) -> None:
    with pytest.raises(WeakPasswordError):
        validate_password_policy(
            password,
            username="ana_user",
            email="ana.perez@example.com",
        )


def test_validate_password_policy_accepts_strong_passphrase() -> None:
    validate_password_policy(
        "verde-montana-rio-azul-42",
        username="ana_user",
        email="ana.perez@example.com",
    )
