from datetime import datetime
from typing import Protocol
from uuid import UUID

from noti_api.application.notifications.inputs import CreateNotificationInput
from noti_api.application.notifications.results import NotificationResult
from noti_api.application.notifications.types import ChannelType, DeliveryStatus


class NotificationRepository(Protocol):
    async def soft_delete(self, notification_id: UUID, user_id: UUID) -> bool: ...

    async def update_notification(
        self,
        notification_id: UUID,
        user_id: UUID,
        title: str | None,
        content: str | None,
    ) -> NotificationResult | None: ...

    async def list_notifications(
        self,
        user_id: UUID,
        limit: int,
        offset: int,
    ) -> tuple[int, list[NotificationResult]]: ...

    async def acquire_channel_quota_lock(self, channel: ChannelType) -> None: ...

    async def get_daily_delivery_usage(
        self,
        channel: ChannelType,
        user_id: UUID,
        since: datetime,
    ) -> tuple[int, int]: ...

    async def create_pending(
        self,
        data: CreateNotificationInput,
        user_id: UUID,
    ) -> NotificationResult: ...

    async def complete_creation(
        self,
        notification_id: UUID,
        user_id: UUID,
        delivery_statuses: dict[UUID, DeliveryStatus],
    ) -> NotificationResult: ...
