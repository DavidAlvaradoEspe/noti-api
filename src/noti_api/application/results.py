from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass
class NotificationCreatorResult:
    id: UUID
    username: str


@dataclass
class NotificationDeliveryResult:
    id: UUID
    destination: str
    delivery_status: str


@dataclass
class NotificationResult:
    id: UUID
    title: str
    content: str
    channel: str
    created_by: NotificationCreatorResult
    created_at: datetime
    updated_at: datetime
    deliveries: list[NotificationDeliveryResult]

@dataclass
class UserPublicResult:
    id: UUID
    username: str