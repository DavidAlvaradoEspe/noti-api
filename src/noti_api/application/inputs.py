from dataclasses import dataclass

from noti_api.application.types import ChannelType


@dataclass
class CreateNotificationInput:
    title: str
    content: str
    channel: ChannelType
    destinations: list[str]

@dataclass
class UpdateUserInput:
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    phone_number: str | None = None