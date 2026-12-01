from noti_api.application.notifications.inputs import CreateNotificationInput

from uuid import UUID
from noti_api.application.notifications.results import NotificationResult
import logging

from collections.abc import Callable

from noti_api.application.notifications.channels import Channel, ChannelDeliveryError
from noti_api.application.notifications.types import ChannelType, DeliveryStatus
from noti_api.application.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)

class NotificationService:
    """Service responsible for orchestrating notification creation and delivery."""

    def __init__(self,
                 uow_factory: Callable[[], UnitOfWork],
                 channel_selector: Callable[[ChannelType], Channel],
                 ):
        self.uow_factory = uow_factory
        self.channel_selector = channel_selector

    async def create_and_send(
        self, data: CreateNotificationInput, user_id: UUID
    ) -> NotificationResult:
        async with self.uow_factory() as work:
            notification = await work.notifications.create_pending(
                data=data,
                user_id=user_id,
            )

            channel = self.channel_selector(data.channel)
            delivery_statuses: dict[UUID, DeliveryStatus] = {}

            for delivery in notification.deliveries:
                try:
                    await channel.send_notification(
                        title=notification.title,
                        content=notification.content,
                        destination=delivery.destination,
                    )
                    delivery_statuses[delivery.id] = DeliveryStatus.SENT
                except ChannelDeliveryError as exc:
                    logger.warning(
                        "Failed to send notification to %s via %s: %s",
                        delivery.destination,
                        notification.channel,
                        exc,
                    )
                    delivery_statuses[delivery.id] = DeliveryStatus.FAILED

            result = await work.notifications.complete_creation(
                notification_id=notification.id,
                user_id=user_id,
                delivery_statuses=delivery_statuses,
            )
            await work.commit()
            return result

    async def delete_notification(self, notification_id: UUID, user_id: UUID) -> bool:
        async with self.uow_factory() as work:
            deleted = await work.notifications.soft_delete(
                notification_id,
                user_id,
            )
            if deleted:
                await work.commit()
            return deleted

    async def update_notification(
            self,
            notification_id: UUID,
            user_id: UUID,
            title: str | None,
            content: str | None,
    ) -> NotificationResult | None:
        async with self.uow_factory() as work:
            result = await work.notifications.update_notification(
                notification_id=notification_id,
                user_id=user_id,
                title=title,
                content=content,
            )
            if result is not None:
                await work.commit()
            return result

    async def list_notifications(
            self,
            user_id: UUID,
            limit: int,
            offset: int,
    ) -> tuple[int, list[NotificationResult]]:
        async with self.uow_factory() as work:
            return await work.notifications.list_notifications(
                user_id=user_id,
                limit=limit,
                offset=offset,
            )
