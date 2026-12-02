from noti_api.application.users.inputs import NewUserData


def make_new_user_data(
    *,
    username: str = "usuario_test",
    email: str = "ana@example.com",
    phone_number: str = "+593999000111",
) -> NewUserData:
    return NewUserData(
        username=username,
        first_name="Ana",
        last_name="Perez",
        email=email,
        phone_number=phone_number,
        password_hash="hash-de-prueba",
    )


def make_registration_payload(
    *,
    username: str = "usuario_test",
    email: str = "ana@example.com",
    phone_number: str = "+593999000111",
) -> dict[str, str]:
    return {
        "username": username,
        "first_name": "Ana",
        "last_name": "Perez",
        "email": email,
        "phone_number": phone_number,
        "password": "contrasena-de-prueba",
    }
