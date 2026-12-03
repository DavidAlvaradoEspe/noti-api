import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from noti_api.application.notifications.types import ChannelType
from noti_api.infrastructure.persistence.database.base import Base

if TYPE_CHECKING:
    from noti_api.infrastructure.persistence.models.notification_delivery import (
        NotificationDelivery,
    )
    from noti_api.infrastructure.persistence.models.user import User


class Notification(Base):
    __tablename__ = "notification"
    __table_args__ = (
        Index(
            "ix_notification_channel_created_at_created_by_id",
            "channel",
            "created_at",
            "created_by_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid7)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    content: Mapped[str] = mapped_column(String(1000), nullable=False)
    channel: Mapped[ChannelType] = mapped_column(
        Enum(
            ChannelType,
            native_enum=False,
            create_constraint=False,
            length=32,
        ),
        nullable=False,
    )

    created_by_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    created_by: Mapped[User] = relationship(back_populates="notifications")
    deliveries: Mapped[list[NotificationDelivery]] = relationship(
        back_populates="notification",
        cascade="all, delete-orphan",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    def soft_delete(self) -> None:
        """Mark the notification as logically deleted."""
        if self.is_deleted:
            raise ValueError("Notification is already deleted")
        self.deleted_at = datetime.now(UTC)

    def restore(self) -> None:
        """Restore a previously deleted notification."""
        if not self.is_deleted:
            raise ValueError("Notification is not deleted")
        self.deleted_at = None

    @property
    def is_deleted(self) -> bool:
        """Check whether the notification has been soft-deleted."""
        return self.deleted_at is not None
