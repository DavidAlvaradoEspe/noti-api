from datetime import UTC, datetime
import json

from noti_api.application.notifications.channels import Channel, ChannelDeliveryError


class PushChannel(Channel):
    """Simulates a Push Notification provider (e.g. Firebase Cloud Messaging / Apple APNs)."""

    async def send_notification(
        self, title: str, content: str, destination: str
    ) -> None:
        """Validates device token, formats payload, and records delivery status."""
        # 1. Validate device token (FCM/APNs tokens are typically alphanumeric and >= 32 chars)
        if len(destination.strip()) < 32:
            raise ChannelDeliveryError(
                f"Invalid device token: '{destination}'. Device tokens must be at least 32 characters."
            )

        # 2. Format the push notification payload
        payload = {
            "to": destination,
            "notification": {
                "title": title,
                "body": content,
            },
            "data": {
                "click_action": "FLUTTER_NOTIFICATION_CLICK",
                "sound": "default",
            },
        }

        # 3. Record/log the delivery status with timestamp
        timestamp = datetime.now(UTC).isoformat()
        logged_payload = {**payload, "to": "[REDACTED]"}
        payload_json = json.dumps(logged_payload)
        print(
            f"[{timestamp}] [PUSH SENT] Token: {destination[:12]}... | "
            f"Payload: {payload_json}"
        )
