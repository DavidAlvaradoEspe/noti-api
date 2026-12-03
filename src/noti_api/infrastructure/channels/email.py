import re
from datetime import UTC, datetime

from noti_api.application.notifications.channels import Channel, ChannelDeliveryError

# Standard RFC 5322 regex approximation for basic email validation
EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")


class EmailChannel(Channel):
    """Simulates an Email delivery provider (e.g. SMTP, SendGrid, Amazon SES)."""

    async def send_notification(
        self, title: str, content: str, destination: str
    ) -> None:
        """Validates recipient format, generates template, and records email dispatch."""
        # 1. Validate recipient email format
        if not EMAIL_REGEX.fullmatch(destination):
            raise ChannelDeliveryError(
                f"Invalid email recipient format: '{destination}'."
            )

        # 2. Generate email template
        html_template = (
            f"<!DOCTYPE html><html><body>"
            f"<h2>{title}</h2>"
            f"<p>{content}</p>"
            f"<hr><small>Sent via Noti-API</small>"
            f"</body></html>"
        )

        # 3. Record/log the email dispatch with timestamp
        timestamp = datetime.now(UTC).isoformat()
        print(
            f"[{timestamp}] [EMAIL SENT] To: {destination} | Subject: {title} | "
            f"Template size: {len(html_template)} bytes"
        )
