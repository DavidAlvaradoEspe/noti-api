from noti_api.application.users.inputs import NewUserData


def make_new_user_data(
    *,
    username: str = "test_user",
    email: str = "ana@example.com",
    phone_number: str = "+593999000111",
) -> NewUserData:
    return NewUserData(
        username=username,
        first_name="Ana",
        last_name="Perez",
        email=email,
        phone_number=phone_number,
        password_hash="test-password-hash",
    )


def make_registration_payload(
    *,
    username: str = "test_user",
    email: str = "ana@example.com",
    phone_number: str = "+593999000111",
) -> dict[str, str]:
    return {
        "username": username,
        "first_name": "Ana",
        "last_name": "Perez",
        "email": email,
        "phone_number": phone_number,
        "password": "test-strong-password",
    }
