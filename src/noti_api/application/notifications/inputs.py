from dataclasses import dataclass

from noti_api.application.notifications.types import ChannelType


@dataclass
class CreateNotificationInput:
    title: str
    content: str
    channel: ChannelType
    destinations: list[str]
