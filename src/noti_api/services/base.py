from abc import ABC, abstractmethod


class Channel(ABC):

    @abstractmethod
    async def send_notification(self, title: str, content: str, destination: str) -> None:
        pass