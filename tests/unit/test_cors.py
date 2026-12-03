import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from pydantic_settings import SettingsConfigDict

from config import CorsSettings
from noti_api.main import create_app


class _EnvOnlyCorsSettings(CorsSettings):
    model_config = SettingsConfigDict(env_file=None)


def test_cors_settings_rejects_wildcard(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "*")
    with pytest.raises(ValidationError):
        _EnvOnlyCorsSettings()

    with pytest.raises(ValueError, match="wildcard"):
        create_app(cors_allowed_origins=["*"])


def test_cors_settings_parses_and_normalizes_csv(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "CORS_ALLOWED_ORIGINS",
        "HTTPS://App.MySitePage.me/ , http://localhost:4200",
    )
    settings = _EnvOnlyCorsSettings()
    assert settings.cors_allowed_origins == [
        "https://app.mysitepage.me",
        "http://localhost:4200",
    ]


@pytest.mark.asyncio
async def test_cors_allows_configured_origin_and_exposes_retry_after() -> None:
    cors_app = create_app(cors_allowed_origins=["https://app.mysitepage.me"])

    async with AsyncClient(
        transport=ASGITransport(app=cors_app),
        base_url="http://test",
    ) as client:
        preflight = await client.options(
            "/v1/auth/login",
            headers={
                "Origin": "https://app.mysitepage.me",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Authorization, Content-Type",
            },
        )
        actual = await client.get(
            "/openapi.json",
            headers={"Origin": "https://app.mysitepage.me"},
        )

    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == (
        "https://app.mysitepage.me"
    )
    assert preflight.headers.get("access-control-allow-credentials") is None

    assert actual.status_code == 200
    assert actual.headers.get("access-control-allow-origin") == (
        "https://app.mysitepage.me"
    )
    assert actual.headers.get("access-control-expose-headers") == "Retry-After"


@pytest.mark.asyncio
async def test_cors_blocks_disallowed_origin() -> None:
    cors_app = create_app(cors_allowed_origins=["https://app.mysitepage.me"])

    async with AsyncClient(
        transport=ASGITransport(app=cors_app),
        base_url="http://test",
    ) as client:
        preflight = await client.options(
            "/v1/auth/login",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "POST",
            },
        )
        actual = await client.get(
            "/openapi.json",
            headers={"Origin": "https://evil.example.com"},
        )

    assert preflight.status_code == 400
    assert "access-control-allow-origin" not in preflight.headers
    assert "access-control-allow-origin" not in actual.headers
