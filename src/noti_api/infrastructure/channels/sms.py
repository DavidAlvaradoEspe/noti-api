from datetime import UTC, datetime

from noti_api.application.notifications.channels import Channel, ChannelDeliveryError


class SMSChannel(Channel):
    async def send_notification(
        self, title: str, content: str, destination: str
    ) -> None:
        """Simulated SMS delivery."""
        if not destination.startswith("+") or len(destination) < 8:
            raise ChannelDeliveryError(
                f"Invalid phone number format: '{destination}'. Must start with '+' and country code."
            )
        if len(content) > 160:
            raise ChannelDeliveryError(
                f"SMS content exceeds 160 characters limit (got {len(content)})."
            )

        if destination == "+0000000000":
            raise ChannelDeliveryError(
                "SMS Provider network timeout (Simulated failure)."
            )
        timestamp = datetime.now(UTC).isoformat()
        print(
            f" [{timestamp}] [SMS SENT] Destination: {destination} | Title: {title} | Body: {content}"
        )
