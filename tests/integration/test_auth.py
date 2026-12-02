import pytest
from httpx import AsyncClient

from tests.factories.users import make_registration_payload


@pytest.mark.asyncio
async def test_registered_user_can_log_in_and_read_own_profile(
    api_client: AsyncClient,
) -> None:
    registration = make_registration_payload()
    registered = await api_client.post("/v1/auth/register", json=registration)
    assert registered.status_code == 201

    login = await api_client.post(
        "/v1/auth/token",
        data={
            "username": registration["email"],
            "password": registration["password"],
        },
    )
    assert login.status_code == 200
    access_token = login.json()["access_token"]

    profile = await api_client.get(
        "/v1/users/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert profile.status_code == 200
    assert profile.json()["id"] == registered.json()["id"]
    assert profile.json()["username"] == registration["username"]


@pytest.mark.asyncio
async def test_login_rejects_wrong_password(api_client: AsyncClient) -> None:
    registration = make_registration_payload()
    registered = await api_client.post("/v1/auth/register", json=registration)
    assert registered.status_code == 201

    response = await api_client.post(
        "/v1/auth/token",
        data={
            "username": registration["email"],
            "password": "contrasena-incorrecta",
        },
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect email or password"}


@pytest.mark.asyncio
async def test_inactive_user_cannot_get_token(api_client: AsyncClient) -> None:
    registration = make_registration_payload()
    registered = await api_client.post(
        "/v1/auth/register",
        json={**registration, "is_active": False},
    )
    assert registered.status_code == 201
    assert registered.json()["is_active"] is False

    response = await api_client.post(
        "/v1/auth/token",
        data={
            "username": registration["email"],
            "password": registration["password"],
        },
    )

    assert response.status_code == 403
    assert response.json() == {"detail": "Inactive user account"}


@pytest.mark.asyncio
async def test_profile_requires_bearer_token(api_client: AsyncClient) -> None:
    response = await api_client.get("/v1/users/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
