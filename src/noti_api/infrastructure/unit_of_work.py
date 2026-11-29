from typing import Self
from types import TracebackType
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from noti_api.application.notification_repository import NotificationRepository
from noti_api.infrastructure.notification_repository import (
    SqlAlchemyNotificationRepository,
)


class SqlAlchemyUnitOfWork:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
    ):
        self._session_factory = session_factory
        self._session: AsyncSession
        self.notifications: NotificationRepository

    async def __aenter__(self) -> Self:
        self._session = self._session_factory()
        self.notifications = SqlAlchemyNotificationRepository(
            self._session
        )
        return self

    async def __aexit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
    ) -> None:
        try:
            await self.rollback()
        finally:
            await self._session.close()

    async def commit(self) -> None:
        await self._session.commit()

    async def rollback(self) -> None:
        await self._session.rollback()