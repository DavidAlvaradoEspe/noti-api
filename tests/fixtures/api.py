from collections.abc import AsyncIterator, Callable
from functools import partial

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict
from sqlalchemy import URL
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from config import Settings, get_settings
from noti_api.application.notifications.channels import Channel
from noti_api.application.notifications.types import ChannelType
from noti_api.infrastructure.channels.factory import ChannelFactory
from noti_api.infrastructure.persistence.database.base import check_database_health
from noti_api.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from noti_api.main import app
from noti_api.presentation.dependencies.services import (
    get_channel_selector,
    get_database_health_checker,
    get_password_checker,
    get_unit_of_work_factory,
)
from tests.fakes.channels import FakeEmailChannel
from tests.fakes.security import FakePasswordChecker


class _TestSettings(Settings):
    model_config = SettingsConfigDict(env_file=None)


@pytest.fixture
def test_settings(database_url: URL) -> Settings:
    return _TestSettings(
        secret_key=SecretStr("fixed-secret-for-integration-tests-only"),
        algorithm="HS256",
        access_token_expire_minutes=30,
        database_url=database_url.render_as_string(hide_password=False),
        ses_from_email="noreply@example.test",
    )


@pytest.fixture
def fake_email_channel() -> FakeEmailChannel:
    return FakeEmailChannel()


@pytest_asyncio.fixture
async def api_client(
    session_factory: async_sessionmaker[AsyncSession],
    uow_factory: Callable[[], SqlAlchemyUnitOfWork],
    test_settings: Settings,
    fake_email_channel: FakeEmailChannel,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[AsyncClient]:
    password_checker = FakePasswordChecker()

    def select_channel(channel_type: ChannelType) -> Channel:
        if channel_type is ChannelType.EMAIL:
            return fake_email_channel
        return ChannelFactory.get_channel(channel_type)

    monkeypatch.setitem(app.dependency_overrides, get_settings, lambda: test_settings)
    monkeypatch.setitem(
        app.dependency_overrides, get_unit_of_work_factory, lambda: uow_factory
    )
    monkeypatch.setitem(
        app.dependency_overrides,
        get_database_health_checker,
        lambda: partial(check_database_health, session_factory=session_factory),
    )
    monkeypatch.setitem(
        app.dependency_overrides, get_password_checker, lambda: password_checker
    )
    monkeypatch.setitem(
        app.dependency_overrides, get_channel_selector, lambda: select_channel
    )

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client
