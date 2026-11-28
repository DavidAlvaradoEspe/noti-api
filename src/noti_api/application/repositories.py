from typing import Protocol
from uuid import UUID

from noti_api.application.results import NotificationResult


class NotificationRepository(Protocol):
    async def soft_delete(
        self, notification_id: UUID, user_id: UUID
    ) -> bool:
        ...

    async def update_notification(
        self,
        notification_id: UUID,
        user_id: UUID,
        title: str | None,
        content: str | None,
    ) -> NotificationResult | None:
        ...

    async def list_notifications(
        self,
        user_id: UUID,
        limit: int,
        offset: int,
    ) -> tuple[int, list[NotificationResult]]:
        ...
