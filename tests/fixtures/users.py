from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import pytest
from httpx import AsyncClient

from noti_api.application.users.inputs import NewUserData
from tests.factories.users import make_new_user_data


@pytest.fixture
def new_user_data() -> NewUserData:
    return make_new_user_data()


@dataclass(frozen=True)
class AuthenticatedUser:
    id: str
    headers: dict[str, str]


type RegisterAndLogin = Callable[[dict[str, str]], Awaitable[AuthenticatedUser]]


@pytest.fixture
def register_and_login(api_client: AsyncClient) -> RegisterAndLogin:
    async def create_user(registration: dict[str, str]) -> AuthenticatedUser:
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
        token = login.json()["access_token"]
        return AuthenticatedUser(
            id=registered.json()["id"],
            headers={"Authorization": f"Bearer {token}"},
        )

    return create_user
