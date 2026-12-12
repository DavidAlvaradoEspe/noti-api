from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from config import Settings, get_settings
from noti_api.application.auth.inputs import RegisterUserInput
from noti_api.application.users.results import PrivateUserResult
from noti_api.main import app
from noti_api.presentation.dependencies.services import get_auth_service


class _UnitSettings(Settings):
    model_config = SettingsConfigDict(env_file=None)


class _SpyAuthService:
    def __init__(self) -> None:
        self.register_calls: list[RegisterUserInput] = []

    async def register_user(self, data: RegisterUserInput) -> PrivateUserResult:
        self.register_calls.append(data)
        return PrivateUserResult(
            id=uuid4(),
            username=data.username,
            first_name=data.first_name,
            last_name=data.last_name,
            email=data.email,
            phone_number=data.phone_number,
            is_active=data.is_active,
        )


def _make_settings(invite_code: str | None) -> Settings:
    return _UnitSettings(
        secret_key=SecretStr("unit-test-secret"),
        database_url="postgresql+asyncpg://u:p@127.0.0.1:5432/noti",
        ses_from_email="noreply@example.test",
        registration_invite_code=invite_code,  # type: ignore[arg-type]
    )


def _register_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "username": "alice_user",
        "first_name": "Alice",
        "last_name": "Doe",
        "email": "alice@example.com",
        "phone_number": "+15551234567",
        "password": "StrongPassword!123",
    }
    payload.update(overrides)
    return payload


def test_settings_blank_invite_code_normalizes_to_none() -> None:
    assert _make_settings(None).registration_invite_code is None
    assert _make_settings("").registration_invite_code is None
    assert _make_settings("   ").registration_invite_code is None
    secret = _make_settings("  demo-2026  ").registration_invite_code
    assert secret is not None
    assert secret.get_secret_value() == "demo-2026"
    max_len_secret = _make_settings("a" * 128).registration_invite_code
    assert max_len_secret is not None
    assert len(max_len_secret.get_secret_value()) == 128


def test_settings_rejects_invite_code_over_128_chars() -> None:
    with pytest.raises(ValueError, match="at most 128 characters"):
        _make_settings("a" * 129)


@pytest.mark.asyncio
async def test_register_allows_open_signup_when_invite_code_not_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spy_auth = _SpyAuthService()
    monkeypatch.setitem(
        app.dependency_overrides, get_settings, lambda: _make_settings(None)
    )
    monkeypatch.setitem(app.dependency_overrides, get_auth_service, lambda: spy_auth)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post("/v1/auth/register", json=_register_payload())

    assert response.status_code == 201
    assert len(spy_auth.register_calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "provided_code",
    [None, "", "   ", "wrong-code", "invitación-incorrecta"],
)
async def test_register_rejects_missing_or_invalid_invite_code_before_service(
    provided_code: str | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spy_auth = _SpyAuthService()
    monkeypatch.setitem(
        app.dependency_overrides,
        get_settings,
        lambda: _make_settings("noti-secret-invite"),
    )
    monkeypatch.setitem(app.dependency_overrides, get_auth_service, lambda: spy_auth)

    payload = _register_payload()
    if provided_code is not None:
        payload["invite_code"] = provided_code

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post("/v1/auth/register", json=payload)

    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid or missing invite code"
    assert spy_auth.register_calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("configured_code", "provided_code"),
    [
        ("noti-secret-invite", "  noti-secret-invite  "),
        ("invitación-2026", "invitación-2026"),
    ],
)
async def test_register_accepts_matching_invite_code(
    configured_code: str,
    provided_code: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spy_auth = _SpyAuthService()
    monkeypatch.setitem(
        app.dependency_overrides,
        get_settings,
        lambda: _make_settings(configured_code),
    )
    monkeypatch.setitem(app.dependency_overrides, get_auth_service, lambda: spy_auth)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/v1/auth/register",
            json=_register_payload(invite_code=provided_code),
        )

    assert response.status_code == 201
    assert len(spy_auth.register_calls) == 1
