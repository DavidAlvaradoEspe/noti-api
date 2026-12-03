import logging
from types import SimpleNamespace

import botocore.session
import pytest
from botocore.exceptions import EndpointConnectionError, NoCredentialsError
from botocore.stub import Stubber
from pydantic import SecretStr, ValidationError
from pydantic_settings import SettingsConfigDict

from config import Settings
from noti_api.application.notifications.channels import ChannelDeliveryError
from noti_api.application.notifications.types import ChannelType
from noti_api.infrastructure.channels.ses_email import SesEmailChannel
from noti_api.infrastructure.channels.sms import SMSChannel
from noti_api.presentation.dependencies.services import get_channel_selector


class _IsolatedSettings(Settings):
    model_config = SettingsConfigDict(env_file=None)


def _make_stubbed_ses_client():
    session = botocore.session.get_session()
    client = session.create_client(
        "sesv2",
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )
    return client


@pytest.mark.asyncio
async def test_ses_email_channel_sends_escaped_html_and_plain_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = _make_stubbed_ses_client()
    channel = SesEmailChannel(client=client, from_email="noreply@mysitepage.me")
    recipient = "user@example.com"
    title = "Alerta\n<script>alert(1)</script>"
    content = "Linea 1\n<b>Linea 2</b>"

    expected_params = {
        "FromEmailAddress": "noreply@mysitepage.me",
        "Destination": {"ToAddresses": [recipient]},
        "Content": {
            "Simple": {
                "Subject": {
                    "Data": "Alerta <script>alert(1)</script>",
                    "Charset": "UTF-8",
                },
                "Body": {
                    "Text": {
                        "Data": f"{title}\n\n{content}\n\n--\nSent via Noti-API",
                        "Charset": "UTF-8",
                    },
                    "Html": {
                        "Data": (
                            "<!DOCTYPE html><html><body>"
                            "<h2>Alerta\n&lt;script&gt;alert(1)&lt;/script&gt;</h2>"
                            "<p>Linea 1<br>&lt;b&gt;Linea 2&lt;/b&gt;</p>"
                            "<hr><small>Sent via Noti-API</small>"
                            "</body></html>"
                        ),
                        "Charset": "UTF-8",
                    },
                },
            }
        },
    }

    with (
        Stubber(client) as stubber,
        caplog.at_level(
            logging.INFO, logger="noti_api.infrastructure.channels.ses_email"
        ),
    ):
        stubber.add_response(
            "send_email",
            {"MessageId": "01000190-test-message-id"},
            expected_params,
        )
        await channel.send_notification(
            title=title,
            content=content,
            destination=recipient,
        )
        stubber.assert_no_pending_responses()

    assert "01000190-test-message-id" in caplog.text
    assert recipient not in caplog.text
    assert "Linea 1" not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "invalid_destination",
    ["not-an-email", "missing-domain@", "user@example.com\n"],
)
async def test_ses_email_channel_rejects_invalid_destination(
    invalid_destination: str,
) -> None:
    client = _make_stubbed_ses_client()
    channel = SesEmailChannel(client=client, from_email="noreply@mysitepage.me")

    with Stubber(client) as stubber:
        with pytest.raises(ChannelDeliveryError, match="Invalid email recipient"):
            await channel.send_notification(
                title="Hola",
                content="Contenido",
                destination=invalid_destination,
            )
        stubber.assert_no_pending_responses()


@pytest.mark.asyncio
async def test_ses_email_channel_rejects_blank_subject() -> None:
    client = _make_stubbed_ses_client()
    channel = SesEmailChannel(client=client, from_email="noreply@mysitepage.me")

    with Stubber(client) as stubber:
        with pytest.raises(ChannelDeliveryError, match="subject"):
            await channel.send_notification(
                title=" \r\n ",
                content="Contenido",
                destination="user@example.com",
            )
        stubber.assert_no_pending_responses()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error_code",
    [
        "MessageRejected",
        "MailFromDomainNotVerifiedException",
        "AccountSuspendedException",
    ],
)
async def test_ses_email_channel_maps_ses_client_errors_to_delivery_error(
    error_code: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = _make_stubbed_ses_client()
    channel = SesEmailChannel(client=client, from_email="noreply@mysitepage.me")
    recipient = "blocked@example.com"

    with (
        Stubber(client) as stubber,
        caplog.at_level(
            logging.ERROR, logger="noti_api.infrastructure.channels.ses_email"
        ),
    ):
        stubber.add_client_error(
            "send_email",
            service_error_code=error_code,
            service_message=f"Email address is not verified: {recipient}",
            http_status_code=400,
        )
        with pytest.raises(ChannelDeliveryError, match=error_code):
            await channel.send_notification(
                title="Prueba",
                content="Cuerpo secreto",
                destination=recipient,
            )
        stubber.assert_no_pending_responses()

    assert error_code in caplog.text
    assert recipient not in caplog.text
    assert "Cuerpo secreto" not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exc_to_raise",
    [
        NoCredentialsError(),
        EndpointConnectionError(endpoint_url="https://email.us-east-1.amazonaws.com"),
    ],
)
async def test_ses_email_channel_maps_botocore_errors_to_delivery_error(
    exc_to_raise: Exception,
) -> None:
    class _FailingClient:
        def send_email(self, **_kwargs):
            raise exc_to_raise

    channel = SesEmailChannel(
        client=_FailingClient(),
        from_email="noreply@mysitepage.me",
    )

    with pytest.raises(ChannelDeliveryError, match=type(exc_to_raise).__name__):
        await channel.send_notification(
            title="Prueba",
            content="Contenido",
            destination="user@example.com",
        )


def test_settings_validates_ses_from_email_and_normalizes_blank_profile() -> None:
    base = {
        "secret_key": SecretStr("unit-test-secret"),
        "database_url": "postgresql+asyncpg://noti:noti@127.0.0.1:5432/noti",
    }

    with pytest.raises(ValidationError):
        _IsolatedSettings(**base)

    with pytest.raises(ValidationError, match="SES_FROM_EMAIL"):
        _IsolatedSettings(**base, ses_from_email="invalid")

    valid = _IsolatedSettings(
        **base,
        aws_profile="   ",
        ses_from_email="  noreply@mysitepage.me  ",
    )
    assert valid.aws_profile is None
    assert valid.ses_from_email == "noreply@mysitepage.me"


def test_channel_selector_uses_ses_for_email_and_requires_initialized_client() -> None:
    base = {
        "secret_key": SecretStr("unit-test-secret"),
        "database_url": "postgresql+asyncpg://noti:noti@127.0.0.1:5432/noti",
        "ses_from_email": "noreply@mysitepage.me",
    }
    fake_client = _make_stubbed_ses_client()
    fake_request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(ses_client=fake_client))
    )

    settings = _IsolatedSettings(**base)
    selector = get_channel_selector(fake_request, settings)  # type: ignore[arg-type]
    assert isinstance(selector(ChannelType.EMAIL), SesEmailChannel)
    assert isinstance(selector(ChannelType.SMS), SMSChannel)

    uninitialized_request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(ses_client=None))
    )
    uninitialized_selector = get_channel_selector(uninitialized_request, settings)  # type: ignore[arg-type]
    with pytest.raises(RuntimeError, match="Amazon SES client is not initialized"):
        uninitialized_selector(ChannelType.EMAIL)
