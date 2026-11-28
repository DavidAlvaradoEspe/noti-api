from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from noti_api.database.pagination import paginate
from noti_api.models.notification import Notification
from noti_api.application.results import (
    NotificationCreatorResult,
    NotificationDeliveryResult,
    NotificationResult,
)

class SqlAlchemyNotificationRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def _to_result(notification: Notification) -> NotificationResult:
        return NotificationResult(
            id=notification.id,
            title=notification.title,
            content=notification.content,
            channel=notification.channel.value,
            created_by=NotificationCreatorResult(
                id=notification.created_by.id,
                username=notification.created_by.username,
            ),
            created_at=notification.created_at,
            updated_at=notification.updated_at,
            deliveries=[
                NotificationDeliveryResult(
                    id=delivery.id,
                    destination=delivery.destination,
                    delivery_status=delivery.delivery_status.value,
                )
                for delivery in notification.deliveries
            ],
        )

    async def soft_delete(
            self, notification_id: UUID, user_id: UUID
    ) -> bool:
        query = select(Notification).where(
            Notification.id == notification_id,
            Notification.created_by_id == user_id,
            Notification.deleted_at.is_(None),
        )
        result = await self.db.execute(query)
        notification = result.scalars().first()

        if not notification:
            return False

        notification.soft_delete()
        await self.db.commit()
        return True

    async def update_notification(
            self,
            notification_id: UUID,
            user_id: UUID,
            title: str | None,
            content: str | None,
    ) -> NotificationResult | None:
        query = (
            select(Notification)
            .options(
                selectinload(Notification.created_by),
                selectinload(Notification.deliveries),
            )
            .where(
                Notification.id == notification_id,
                Notification.created_by_id == user_id,
                Notification.deleted_at.is_(None),
            )
        )

        result = await self.db.execute(query)

        notification = result.scalars().first()

        if not notification:
            return None

        # Update only permitted fields provided in the payload
        if title is not None:
            notification.title = title
        if content is not None:
            notification.content = content

        await self.db.commit()
        await self.db.refresh(notification, ["created_by", "deliveries", "updated_at"])
        return self._to_result(notification)



    async def list_notifications(
            self,
            user_id: UUID,
            limit: int,
            offset: int
    ) -> tuple[int, list[NotificationResult]]:
        query = (
            select(Notification)
            .options(
                selectinload(Notification.created_by),
                selectinload(Notification.deliveries),
            )
            .where(
                Notification.created_by_id == user_id,
                Notification.deleted_at.is_(None),
            )
            .order_by(Notification.created_at.desc())
        )

        total, notifications = await paginate(self.db, query, limit=limit, offset=offset)

        items = [
            self._to_result(notification)
            for notification in notifications
        ]
        return total, items