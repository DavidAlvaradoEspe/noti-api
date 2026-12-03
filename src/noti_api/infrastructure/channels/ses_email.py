import asyncio
import html
import logging
import re
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from noti_api.application.notifications.channels import Channel, ChannelDeliveryError

logger = logging.getLogger(__name__)

# Standard RFC 5322 regex approximation for basic email validation
EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")


def create_ses_client(
    *,
    region_name: str,
    profile_name: str | None = None,
    timeout_seconds: float = 5.0,
) -> Any:
    """Creates a reusable Amazon SES v2 client using the default AWS credential chain."""
    session = boto3.Session(
        region_name=region_name,
        profile_name=profile_name,
    )
    # SendEmail is non-idempotent (no client request token), so disable SDK-level
    # retries to avoid duplicate deliveries after read timeouts.
    config = Config(
        retries={"total_max_attempts": 1, "mode": "standard"},
        connect_timeout=timeout_seconds,
        read_timeout=timeout_seconds,
    )
    return session.client("sesv2", config=config)


class SesEmailChannel(Channel):
    """Email delivery channel backed by Amazon SES v2."""

    def __init__(self, *, client: Any, from_email: str) -> None:
        self._client = client
        self._from_email = from_email

    async def send_notification(
        self, title: str, content: str, destination: str
    ) -> None:
        """Validates recipient format and dispatches the email through Amazon SES v2."""
        if not EMAIL_REGEX.fullmatch(destination):
            raise ChannelDeliveryError("Invalid email recipient format.")

        subject = title.replace("\r", " ").replace("\n", " ").strip()
        if not subject:
            raise ChannelDeliveryError("Email subject cannot be empty.")

        text_body = f"{title}\n\n{content}\n\n--\nSent via Noti-API"
        escaped_title = html.escape(title)
        escaped_content = html.escape(content).replace("\n", "<br>")
        html_body = (
            "<!DOCTYPE html><html><body>"
            f"<h2>{escaped_title}</h2>"
            f"<p>{escaped_content}</p>"
            "<hr><small>Sent via Noti-API</small>"
            "</body></html>"
        )

        await asyncio.to_thread(
            self._send_email_sync,
            destination=destination,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )

    def _send_email_sync(
        self,
        *,
        destination: str,
        subject: str,
        text_body: str,
        html_body: str,
    ) -> None:
        try:
            response = self._client.send_email(
                FromEmailAddress=self._from_email,
                Destination={"ToAddresses": [destination]},
                Content={
                    "Simple": {
                        "Subject": {"Data": subject, "Charset": "UTF-8"},
                        "Body": {
                            "Text": {"Data": text_body, "Charset": "UTF-8"},
                            "Html": {"Data": html_body, "Charset": "UTF-8"},
                        },
                    }
                },
            )
        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code", "Unknown")
            request_id = exc.response.get("ResponseMetadata", {}).get(
                "RequestId", "unknown"
            )
            logger.error(
                "Amazon SES delivery failed (code=%s, request_id=%s)",
                error_code,
                request_id,
            )
            raise ChannelDeliveryError(
                f"Amazon SES delivery failed (code={error_code}, "
                f"request_id={request_id})."
            ) from exc
        except BotoCoreError as exc:
            error_type = type(exc).__name__
            logger.error("Amazon SES client error (%s)", error_type)
            raise ChannelDeliveryError(
                f"Amazon SES client error ({error_type})."
            ) from exc

        message_id = response.get("MessageId", "unknown")
        logger.info("Email accepted by Amazon SES (message_id=%s)", message_id)
