from abc import ABC, abstractmethod


class ChannelDeliveryError(Exception):
    pass


class Channel(ABC):
    @abstractmethod
    async def send_notification(
        self, title: str, content: str, destination: str
    ) -> None:
        pass
