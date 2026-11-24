import uuid
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Uuid, String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from noti_api.database.base import Base

if TYPE_CHECKING:
    from noti_api.models.notification import Notification


class DeliveryStatus(str, Enum):
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"

class NotificationDelivery(Base):
    __tablename__ = "notification_delivery"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid7)
    destination: Mapped[str] = mapped_column(String(100), nullable=False)
    delivery_status: Mapped[DeliveryStatus] = mapped_column(
        nullable=False,
        default=DeliveryStatus.PENDING
    )
    notification_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("notification.id"),
        nullable=False,
        index=True,
    )
    notification: Mapped["Notification"] = relationship(back_populates="deliveries")