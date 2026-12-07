import threading
from collections.abc import Callable

import pytest
from httpx import AsyncClient

from noti_api.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from noti_api.infrastructure.security.password_hasher import PwdlibPasswordHasher
from tests.factories.users import make_registration_payload


@pytest.mark.asyncio
@pytest.mark.parametrize("token_path", ["/v1/auth/token", "/v1/auth/login"])
async def test_registered_user_can_log_in_and_read_own_profile(
    api_client: AsyncClient,
    token_path: str,
) -> None:
    registration = make_registration_payload()
    registered = await api_client.post("/v1/auth/register", json=registration)
    assert registered.status_code == 201

    login = await api_client.post(
        token_path,
        data={
            "username": registration["email"],
            "password": registration["password"],
        },
    )
    assert login.status_code == 200
    assert login.headers["Cache-Control"] == "no-store"
    assert login.headers["Pragma"] == "no-cache"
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
            "password": "wrong-password",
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


@pytest.mark.asyncio
async def test_registration_rejects_weak_password(
    api_client: AsyncClient,
    uow_factory: Callable[[], SqlAlchemyUnitOfWork],
) -> None:
    registration = {
        **make_registration_payload(),
        "password": "my-test_user-pass",
    }

    response = await api_client.post("/v1/auth/register", json=registration)

    assert response.status_code == 400
    assert response.json() == {"detail": "Password must not contain your username"}
    async with uow_factory() as uow:
        assert await uow.users.email_exists(registration["email"]) is False


@pytest.mark.asyncio
async def test_registration_does_not_block_compromised_password_when_policy_passes(
    api_client: AsyncClient,
) -> None:
    registration = {
        **make_registration_payload(),
        "password": "compromised-test-password",
    }

    response = await api_client.post("/v1/auth/register", json=registration)

    assert response.status_code == 201
    assert response.json()["email"] == registration["email"]


@pytest.mark.asyncio
async def test_password_check_reports_compromised_and_safe_passwords(
    api_client: AsyncClient,
) -> None:
    leaked = await api_client.post(
        "/v1/auth/password-check",
        json={"password": "compromised-test-password"},
    )
    assert leaked.status_code == 200
    assert leaked.headers["cache-control"] == "no-store"
    assert leaked.json() == {"compromised": True}

    safe = await api_client.post(
        "/v1/auth/password-check",
        json={"password": "unique-safe-passphrase"},
    )
    assert safe.status_code == 200
    assert safe.headers["cache-control"] == "no-store"
    assert safe.json() == {"compromised": False}

    empty = await api_client.post(
        "/v1/auth/password-check",
        json={"password": ""},
    )
    assert empty.status_code == 422


@pytest.mark.asyncio
async def test_unknown_email_runs_dummy_check_off_event_loop(
    api_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    loop_thread = threading.get_ident()
    worker_threads = []
    verify_dummy = PwdlibPasswordHasher.verify_dummy

    def record_verification(hasher: PwdlibPasswordHasher, password: str) -> None:
        worker_threads.append(threading.get_ident())
        verify_dummy(hasher, password)

    monkeypatch.setattr(PwdlibPasswordHasher, "verify_dummy", record_verification)
    response = await api_client.post(
        "/v1/auth/token",
        data={"username": "absent@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect email or password"}
    assert len(worker_threads) == 1
    assert worker_threads[0] != loop_thread
