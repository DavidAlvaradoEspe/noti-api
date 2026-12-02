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
