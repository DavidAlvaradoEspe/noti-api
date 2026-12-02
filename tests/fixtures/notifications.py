import pytest

from noti_api.application.notifications.channels import ChannelDeliveryError
from noti_api.infrastructure.channels.email import EmailChannel


@pytest.fixture
def fail_first_email_delivery(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    attempted_destinations: list[str] = []

    async def send_notification(
        self: EmailChannel, title: str, content: str, destination: str
    ) -> None:
        attempted_destinations.append(destination)
        if len(attempted_destinations) == 1:
            raise ChannelDeliveryError("Fallo de entrega simulado")

    monkeypatch.setattr(EmailChannel, "send_notification", send_notification)
    return attempted_destinations
