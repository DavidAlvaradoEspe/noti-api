from collections.abc import AsyncIterator, Callable

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict
from sqlalchemy import URL

from config import Settings, get_settings
from noti_api.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from noti_api.main import app
from noti_api.presentation.dependencies.services import (
    get_password_checker,
    get_unit_of_work_factory,
)
from tests.fakes.security import FakePasswordChecker


class _TestSettings(Settings):
    model_config = SettingsConfigDict(env_file=None)


@pytest_asyncio.fixture
async def api_client(
    uow_factory: Callable[[], SqlAlchemyUnitOfWork],
    database_url: URL,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[AsyncClient]:
    settings = _TestSettings(
        secret_key=SecretStr("fixed-secret-for-integration-tests-only"),
        algorithm="HS256",
        access_token_expire_minutes=30,
        database_url=database_url.render_as_string(hide_password=False),
    )
    password_checker = FakePasswordChecker()
    monkeypatch.setitem(app.dependency_overrides, get_settings, lambda: settings)
    monkeypatch.setitem(
        app.dependency_overrides, get_unit_of_work_factory, lambda: uow_factory
    )
    monkeypatch.setitem(
        app.dependency_overrides, get_password_checker, lambda: password_checker
    )

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client
