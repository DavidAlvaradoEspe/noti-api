import pytest
from httpx import AsyncClient

from noti_api.main import app
from noti_api.presentation.dependencies.services import get_database_health_checker


@pytest.mark.asyncio
async def test_liveness_returns_ok(api_client: AsyncClient) -> None:
    response = await api_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers.get("cache-control") == "no-store"


@pytest.mark.asyncio
async def test_readiness_returns_ok_when_database_is_reachable(
    api_client: AsyncClient,
) -> None:
    response = await api_client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
    assert response.headers.get("cache-control") == "no-store"


@pytest.mark.asyncio
async def test_readiness_returns_503_when_database_is_unavailable(
    api_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def failing_check() -> bool:
        return False

    monkeypatch.setitem(
        app.dependency_overrides,
        get_database_health_checker,
        lambda: failing_check,
    )

    response = await api_client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}
    assert response.headers.get("cache-control") == "no-store"
