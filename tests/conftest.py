import asyncio
import re
from collections.abc import AsyncIterator, Callable
from pathlib import Path

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, pool, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

import noti_api.infrastructure.persistence.models.notification  # noqa: F401
import noti_api.infrastructure.persistence.models.notification_delivery  # noqa: F401
import noti_api.infrastructure.persistence.models.user  # noqa: F401
from noti_api.infrastructure.persistence.database.base import Base
from noti_api.infrastructure.persistence.unit_of_work import (
    SqlAlchemyUnitOfWork,
)

pytest_plugins = [
    "tests.fixtures.api",
    "tests.fixtures.notifications",
    "tests.fixtures.users",
]

_SAFE_DB_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")
_TEST_DB_NAME_RE = re.compile(r"(^|_)test($|_)", re.IGNORECASE)


class _TestDatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    test_database_url: str | None = None
    database_url: str | None = None


def _normalized_pg_target(url: URL) -> tuple[str, int, str]:
    host = (url.host or "localhost").lower()
    if host in {"127.0.0.1", "::1"}:
        host = "localhost"
    return (host, url.port or 5432, url.database or "")


def _resolve_test_database_url() -> URL:
    settings = _TestDatabaseSettings()
    app_url = make_url(settings.database_url) if settings.database_url else None

    if settings.test_database_url:
        url = make_url(settings.test_database_url)
    elif app_url is not None:
        if not app_url.drivername.startswith("postgresql") or not app_url.database:
            raise RuntimeError(
                "Define TEST_DATABASE_URL o un DATABASE_URL de PostgreSQL para "
                "ejecutar tests de integracion."
            )
        url = app_url.set(database=f"{app_url.database}_test")
    else:
        raise RuntimeError(
            "Define TEST_DATABASE_URL o DATABASE_URL (PostgreSQL) en .env o "
            "variables de entorno para ejecutar tests de integracion."
        )

    if not url.drivername.startswith("postgresql"):
        raise RuntimeError(
            f"TEST_DATABASE_URL debe usar PostgreSQL, se recibio: {url.drivername}"
        )

    db_name = url.database or ""
    if not _SAFE_DB_NAME_RE.fullmatch(db_name) or not _TEST_DB_NAME_RE.search(db_name):
        raise RuntimeError(
            f"Por seguridad, el nombre de la base de datos de test debe ser "
            f"alfanumerico/guion bajo e incluir el segmento 'test' "
            f"(ej. 'noti_test'; se recibio: {db_name!r})."
        )

    if (
        app_url is not None
        and app_url.drivername.startswith("postgresql")
        and _normalized_pg_target(url) == _normalized_pg_target(app_url)
    ):
        raise RuntimeError(
            "Por seguridad, TEST_DATABASE_URL no puede apuntar a la misma base "
            "de datos que DATABASE_URL."
        )

    return url


async def _ensure_test_database_exists(test_url: URL) -> None:
    admin_url = test_url.set(database="postgres")
    engine = create_async_engine(
        admin_url,
        isolation_level="AUTOCOMMIT",
        poolclass=pool.NullPool,
    )
    try:
        async with engine.connect() as conn:
            result = await conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": test_url.database},
            )
            if result.scalar() is None:
                await conn.execute(text(f'CREATE DATABASE "{test_url.database}"'))
    except (OSError, OperationalError) as exc:
        target = f"{test_url.host or 'localhost'}:{test_url.port or 5432}"
        raise RuntimeError(
            f"No se pudo conectar al servidor PostgreSQL de tests ({target}). "
            "Levantalo con `docker compose --profile test up -d --wait db-test` "
            "o ejecuta `uv run poe test`."
        ) from exc
    finally:
        await engine.dispose()


async def _truncate_all_tables(engine: AsyncEngine) -> None:
    table_names = ", ".join(
        f'"{table.name}"' for table in reversed(Base.metadata.sorted_tables)
    )
    if not table_names:
        return
    async with engine.begin() as conn:
        await conn.execute(
            text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE")
        )


@pytest.fixture(scope="session")
def migrated_database_url() -> URL:
    test_url = _resolve_test_database_url()
    asyncio.run(_ensure_test_database_exists(test_url))

    project_root = Path(__file__).resolve().parents[1]
    config = Config()
    config.set_main_option(
        "script_location",
        (project_root / "migrations").as_posix().replace("%", "%%"),
    )
    config.set_main_option(
        "sqlalchemy.url",
        test_url.render_as_string(hide_password=False).replace("%", "%%"),
    )
    command.upgrade(config, "head")
    return test_url


@pytest.fixture
def database_url(migrated_database_url: URL) -> URL:
    return migrated_database_url


@pytest_asyncio.fixture
async def database_engine(
    database_url: URL,
) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(database_url)
    try:
        await _truncate_all_tables(engine)
        yield engine
    finally:
        await _truncate_all_tables(engine)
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
