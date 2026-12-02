import pytest
from httpx import AsyncClient

from tests.factories.users import make_registration_payload
from tests.fixtures.users import RegisterAndLogin


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "body"),
    [
        pytest.param("PATCH", {"username": "nombre_no_autorizado"}, id="edit"),
        pytest.param("DELETE", None, id="deactivate"),
    ],
)
async def test_user_cannot_manage_another_account(
    api_client: AsyncClient,
    register_and_login: RegisterAndLogin,
    method: str,
    body: dict[str, str] | None,
) -> None:
    requester = await register_and_login(make_registration_payload())
    owner_registration = make_registration_payload(
        username="otra_cuenta",
        email="otra@example.com",
        phone_number="+593999000222",
    )
    owner = await register_and_login(owner_registration)

    response = await api_client.request(
        method,
        f"/v1/users/{owner.id}",
        headers=requester.headers,
        json=body,
    )

    assert response.status_code == 403
    assert response.json() == {"detail": "You can only manage your own account"}

    profile = await api_client.get("/v1/users/me", headers=owner.headers)
    assert profile.status_code == 200
    assert profile.json()["username"] == owner_registration["username"]
    assert profile.json()["is_active"] is True


@pytest.mark.asyncio
async def test_existing_token_loses_access_after_account_deactivation(
    api_client: AsyncClient,
    register_and_login: RegisterAndLogin,
) -> None:
    user = await register_and_login(make_registration_payload())
    deactivated = await api_client.delete(
        f"/v1/users/{user.id}", headers=user.headers
    )
    assert deactivated.status_code == 204

    profile = await api_client.get("/v1/users/me", headers=user.headers)

    assert profile.status_code == 403
    assert profile.json() == {"detail": "Inactive user account"}
