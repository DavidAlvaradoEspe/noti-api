from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field
from noti_api.application.notifications.types import ChannelType
from noti_api.application.notifications.types import DeliveryStatus
from noti_api.presentation.schemas.user import UserPublic

class NotificationDeliveryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    destination: str
    delivery_status: DeliveryStatus

class NotificationBase(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    content: str = Field(min_length=1, max_length=1000)
    channel: ChannelType


class NotificationCreate(NotificationBase):
    destinations: list[str] = Field(min_length=1, description="List of destinations (e.g. phone numbers or emails)")


class NotificationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    content: str | None = Field(default=None, min_length=1, max_length=1000)


class NotificationResponse(NotificationBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by: UserPublic
    created_at: datetime
    updated_at: datetime
    deliveries: list[NotificationDeliveryResponse] = []