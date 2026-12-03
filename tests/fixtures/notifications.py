import pytest

from tests.fakes.channels import FakeEmailChannel


@pytest.fixture
def fail_first_email_delivery(fake_email_channel: FakeEmailChannel) -> list[str]:
    fake_email_channel.fail_first = True
    return fake_email_channel.attempted_destinations
