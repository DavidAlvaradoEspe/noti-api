from collections.abc import Callable

import pytest
from httpx import AsyncClient

from noti_api.application.users.errors import (
    EmailAlreadyExistsError,
    UsernameAlreadyExistsError,
)
from noti_api.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from tests.factories.users import make_new_user_data, make_registration_payload
from tests.fixtures.users import RegisterAndLogin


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
        username="other_account",
        email="other@example.com",
        phone_number="+593999000222",
    )
    candidate[field] = duplicate_value

    created = await api_client.post("/v1/auth/register", json=original)
    assert created.status_code == 201

    response = await api_client.post("/v1/auth/register", json=candidate)

    assert response.status_code == 400
    assert response.json() == {"detail": expected_detail}


@pytest.mark.asyncio
async def test_registration_allows_duplicate_phone_number(
    api_client: AsyncClient,
) -> None:
    shared_phone = "+593999000111"
    first = make_registration_payload(
        username="cuenta_uno",
        email="uno@example.com",
        phone_number=shared_phone,
    )
    second = make_registration_payload(
        username="cuenta_dos",
        email="dos@example.com",
        phone_number=shared_phone,
    )

    first_response = await api_client.post("/v1/auth/register", json=first)
    second_response = await api_client.post("/v1/auth/register", json=second)

    assert first_response.status_code == 201
    assert second_response.status_code == 201
    assert first_response.json()["phone_number"] == shared_phone
    assert second_response.json()["phone_number"] == shared_phone


@pytest.mark.asyncio
async def test_update_user_allows_duplicate_phone_number(
    api_client: AsyncClient,
    register_and_login: RegisterAndLogin,
) -> None:
    shared_phone = "+593999000111"
    await register_and_login(
        make_registration_payload(
            username="cuenta_uno",
            email="uno@example.com",
            phone_number=shared_phone,
        )
    )
    second_user = await register_and_login(
        make_registration_payload(
            username="cuenta_dos",
            email="dos@example.com",
            phone_number="+593999000222",
        )
    )

    response = await api_client.patch(
        f"/v1/users/{second_user.id}",
        headers=second_user.headers,
        json={"phone_number": shared_phone},
    )

    assert response.status_code == 200
    assert response.json()["phone_number"] == shared_phone


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("original_overrides", "duplicate_overrides", "expected_error"),
    [
        pytest.param(
            {"username": "Straße"},
            {
                "username": "STRASSE",
                "email": "other@example.com",
                "phone_number": "+593999000222",
            },
            UsernameAlreadyExistsError,
            id="username-unique-constraint",
        ),
        pytest.param(
            {"email": "straße@example.com"},
            {
                "username": "other_user",
                "email": "STRASSE@example.com",
                "phone_number": "+593999000222",
            },
            EmailAlreadyExistsError,
            id="email-unique-constraint",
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
