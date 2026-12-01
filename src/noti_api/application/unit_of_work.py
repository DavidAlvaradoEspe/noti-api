from types import TracebackType
from typing import Protocol, Self

from noti_api.application.notifications.repository import NotificationRepository
from noti_api.application.users.repository import UserRepository

class UnitOfWork(Protocol):
    notifications: NotificationRepository
    users: UserRepository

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
