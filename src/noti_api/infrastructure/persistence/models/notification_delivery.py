import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from noti_api.application.notifications.types import DeliveryStatus
from noti_api.infrastructure.persistence.database.base import Base

if TYPE_CHECKING:
    from noti_api.infrastructure.persistence.models.notification import Notification


class NotificationDelivery(Base):
    __tablename__ = "notification_delivery"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid7)
    destination: Mapped[str] = mapped_column(String(512), nullable=False)
    delivery_status: Mapped[DeliveryStatus] = mapped_column(
        Enum(
            DeliveryStatus,
            native_enum=False,
            create_constraint=False,
            length=32,
        ),
        nullable=False,
        default=DeliveryStatus.PENDING,
    )
    notification_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("notification.id"),
        nullable=False,
        index=True,
    )
    notification: Mapped[Notification] = relationship(back_populates="deliveries")
