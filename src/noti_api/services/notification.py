from sqlalchemy.ext.asyncio import AsyncSession

from noti_api.models.notification import Notification
from noti_api.models.user import User
from noti_api.models.notification_delivery import DeliveryStatus, NotificationDelivery
from noti_api.schemas.notification import NotificationCreate
from noti_api.services.channels.factory import ChannelFactory
from uuid import UUID
from noti_api.application.results import NotificationResult
import logging
from noti_api.services.channels.base import ChannelDeliveryError
from noti_api.application.repositories import NotificationRepository

logger = logging.getLogger(__name__)

class NotificationService:
    """Service responsible for orchestrating notification creation and delivery."""

    def __init__(self, db: AsyncSession, repository: NotificationRepository,):
        self.db = db
        self.repository = repository

    async def create_and_send(
        self, data: NotificationCreate, user: User
    ) -> Notification:
        """Creates a notification with delivery targets, triggers channel sending,

        and updates delivery status accordingly.
        """
        # 1. Create and stage the main notification
        notification = Notification(
            title=data.title,
            content=data.content,
            channel=data.channel,
            created_by_id=user.id,
        )
        self.db.add(notification)
        await self.db.flush()

        # 2. Create delivery records for each recipient in PENDING state
        deliveries: list[NotificationDelivery] = []
        for destination in data.destinations:
            delivery = NotificationDelivery(
                destination=destination,
                delivery_status=DeliveryStatus.PENDING,
                notification_id=notification.id,
            )
            self.db.add(delivery)
            deliveries.append(delivery)

        await self.db.flush()

        # 3. Resolve the polymorphic channel using the factory
        channel = ChannelFactory.get_channel(notification.channel)

        # 4. Trigger sending for each delivery target
        for delivery in deliveries:
            try:
                await channel.send_notification(
                    title=notification.title,
                    content=notification.content,
                    destination=delivery.destination,
                )
                delivery.delivery_status = DeliveryStatus.SENT
            except ChannelDeliveryError as exc:
                logger.warning(
                    "Failed to send notification to %s via %s: %s",
                    delivery.destination,
                    notification.channel,
                    exc,
                )
                delivery.delivery_status = DeliveryStatus.FAILED

        # 5. Commit all changes to the database
        await self.db.commit()

        # 6. Refresh notification with eager-loaded relationships
        await self.db.refresh(notification, ["created_by", "deliveries"])

        return notification

    async def delete_notification(self, notification_id: UUID, user_id: UUID) -> bool:
        return await self.repository.soft_delete(notification_id, user_id)

    async def update_notification(
            self,
            notification_id: UUID,
            user_id: UUID,
            title: str | None,
            content: str | None,
    ) -> NotificationResult | None:
        return await self.repository.update_notification(
            notification_id=notification_id,
            user_id=user_id,
            title=title,
            content=content,
        )

    async def list_notifications(
            self,
            user_id: UUID,
            limit: int,
            offset: int,
    ) -> tuple[int, list[NotificationResult]]:
        return await self.repository.list_notifications(
            user_id=user_id,
            limit=limit,
            offset=offset,
        )
