from dataclasses import dataclass, field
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
class PublicUserResult:
    id: UUID
    username: str

@dataclass
class PrivateUserResult:
    id: UUID
    username: str
    first_name: str
    last_name: str
    email: str
    phone_number: str
    is_active: bool

@dataclass
class UserCredentials:
    id: UUID
    password_hash: str = field(repr=False)
