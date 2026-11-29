from types import TracebackType
from typing import Protocol, Self

from noti_api.application.notification_repository import NotificationRepository


class UnitOfWork(Protocol):
    notifications: NotificationRepository

    async def __aenter__(self) -> Self:
        ...

    async def __aexit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
    ) -> None:
        ...

    async def commit(self) -> None:
        ...

    async def rollback(self) -> None:
        ...
