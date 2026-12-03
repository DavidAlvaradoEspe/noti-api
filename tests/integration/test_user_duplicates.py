from collections.abc import Callable

import pytest
from httpx import AsyncClient

from noti_api.application.users.errors import (
    EmailAlreadyExistsError,
    PhoneNumberAlreadyExistsError,
    UsernameAlreadyExistsError,
)
from noti_api.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from tests.factories.users import make_new_user_data, make_registration_payload


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "original_value", "duplicate_value", "expected_detail"),
    [
        pytest.param(
            "username",
            "CaféUser",
            "CAFE\u0301USER",
            "Username already exists",
            id="username-unicode",
        ),
        pytest.param(
            "email",
            "straße@example.com",
            "STRASSE@example.com",
            "Email already registered",
            id="email-unicode",
        ),
        pytest.param(
            "phone_number",
            "+593999000111",
            "+593999000111",
            "Phone number already registered",
            id="phone",
        ),
    ],
)
async def test_registration_rejects_duplicate(
    api_client: AsyncClient,
    field: str,
    original_value: str,
    duplicate_value: str,
    expected_detail: str,
) -> None:
    original = make_registration_payload()
    original[field] = original_value
    candidate = make_registration_payload(
        username="otra_cuenta",
        email="otra@example.com",
        phone_number="+593999000222",
    )
    candidate[field] = duplicate_value

    created = await api_client.post("/v1/auth/register", json=original)
    assert created.status_code == 201

    response = await api_client.post("/v1/auth/register", json=candidate)

    assert response.status_code == 400
    assert response.json() == {"detail": expected_detail}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("original_overrides", "duplicate_overrides", "expected_error"),
    [
        pytest.param(
            {"username": "Straße"},
            {
                "username": "STRASSE",
                "email": "otra@example.com",
                "phone_number": "+593999000222",
            },
            UsernameAlreadyExistsError,
            id="username-unique-constraint",
        ),
        pytest.param(
            {"email": "straße@example.com"},
            {
                "username": "otro_usuario",
                "email": "STRASSE@example.com",
                "phone_number": "+593999000222",
            },
            EmailAlreadyExistsError,
            id="email-unique-constraint",
        ),
        pytest.param(
            {"phone_number": "+593999000111"},
            {
                "username": "otro_usuario",
                "email": "otra@example.com",
                "phone_number": "+593999000111",
            },
            PhoneNumberAlreadyExistsError,
            id="phone-unique-constraint",
        ),
    ],
)
async def test_database_rejects_duplicate_user_without_service_check(
    uow_factory: Callable[[], SqlAlchemyUnitOfWork],
    original_overrides: dict[str, str],
    duplicate_overrides: dict[str, str],
    expected_error: type[Exception],
) -> None:
    original = make_new_user_data(**original_overrides)
    duplicate = make_new_user_data(**duplicate_overrides)

    async with uow_factory() as uow:
        await uow.users.create_user(original)
        await uow.commit()

    with pytest.raises(expected_error):
        async with uow_factory() as uow:
            await uow.users.create_user(duplicate)
