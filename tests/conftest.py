from pathlib import Path
from sqlalchemy import URL
import pytest
from alembic import command
from shutil import copyfile
from alembic.config import Config
from collections.abc import AsyncIterator, Callable

from noti_api.infrastructure.persistence.unit_of_work import (
    SqlAlchemyUnitOfWork,
)
import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

pytest_plugins = [
    "tests.fixtures.api",
    "tests.fixtures.notifications",
    "tests.fixtures.users",
]

@pytest.fixture
def database_path(
    tmp_path: Path,
    database_template: Path,
) -> Path:
    test_database_path = tmp_path / "test.db"
    copyfile(database_template, test_database_path)
    return test_database_path

@pytest.fixture
def database_url(database_path: Path) -> URL:
    return URL.create(
        drivername="sqlite+aiosqlite",
        database=str(database_path),
    )

@pytest.fixture(scope="session")
def database_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    template_path = (
        tmp_path_factory.mktemp("database_template") / "template.db"
    )
    template_url = URL.create(
        drivername="sqlite+aiosqlite",
        database=str(template_path),
    )
    project_root = Path(__file__).resolve().parents[1]

    config = Config()
    config.set_main_option(
        "script_location",
        (project_root / "migrations").as_posix().replace("%", "%%"),
    )
    config.set_main_option(
        "sqlalchemy.url",
        template_url.render_as_string(
            hide_password=False,
        ).replace("%", "%%"),
    )

    command.upgrade(config, "head")
    return template_path

@pytest_asyncio.fixture
async def database_engine(
    database_url: URL,
) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(database_url)
    try:
        yield engine
    finally:
        await engine.dispose()

@pytest.fixture
def session_factory(
    database_engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=database_engine,
        expire_on_commit=False,
    )

@pytest.fixture
def uow_factory(
    session_factory: async_sessionmaker[AsyncSession],
) -> Callable[[], SqlAlchemyUnitOfWork]:
    def create_uow() -> SqlAlchemyUnitOfWork:
        return SqlAlchemyUnitOfWork(
            session_factory=session_factory,
        )

    return create_uow
