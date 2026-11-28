from dataclasses import dataclass

from noti_api.application.types import ChannelType


@dataclass
class CreateNotificationInput:
    title: str
    content: str
    channel: ChannelType
    destinations: list[str]