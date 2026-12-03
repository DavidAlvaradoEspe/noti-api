from dataclasses import dataclass

from noti_api.application.notifications.channels import Channel, ChannelDeliveryError
from noti_api.infrastructure.channels.ses_email import EMAIL_REGEX


@dataclass(frozen=True)
class SentEmail:
    title: str
    content: str
    destination: str


class FakeEmailChannel(Channel):
    """In-memory test double for email delivery without calling Amazon SES."""

    def __init__(self, *, fail_first: bool = False) -> None:
        self.fail_first = fail_first
        self.attempted_destinations: list[str] = []
        self.sent_messages: list[SentEmail] = []

    async def send_notification(
        self, title: str, content: str, destination: str
    ) -> None:
        self.attempted_destinations.append(destination)
        if self.fail_first and len(self.attempted_destinations) == 1:
            raise ChannelDeliveryError("Fallo de entrega simulado")
        if not EMAIL_REGEX.fullmatch(destination):
            raise ChannelDeliveryError("Invalid email recipient format.")
        self.sent_messages.append(
            SentEmail(title=title, content=content, destination=destination)
        )
