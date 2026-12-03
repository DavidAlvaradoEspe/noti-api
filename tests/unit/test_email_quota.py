from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import SecretStr, ValidationError
from pydantic_settings import SettingsConfigDict

from config import Settings
from noti_api.application.notifications.errors import EmailQuotaExceededError
from noti_api.application.notifications.quota_policy import DailyEmailQuotaPolicy
from noti_api.application.notifications.types import ChannelType


class _IsolatedSettings(Settings):
    model_config = SettingsConfigDict(env_file=None)


class _QuotaRepoStub:
    def __init__(self, *, user_used: int = 0, global_used: int = 0) -> None:
        self.user_used = user_used
        self.global_used = global_used
        self.calls: list[tuple[str, object]] = []

    async def acquire_channel_quota_lock(self, channel: ChannelType) -> None:
        self.calls.append(("lock", channel))

    async def get_daily_delivery_usage(
        self,
        channel: ChannelType,
        user_id,
        since: datetime,
    ) -> tuple[int, int]:
        self.calls.append(("usage", (channel, user_id, since)))
        return self.user_used, self.global_used


def _base_settings() -> dict[str, object]:
    return {
        "secret_key": SecretStr("unit-test-secret"),
        "database_url": "postgresql+asyncpg://noti:noti@127.0.0.1:5432/noti",
        "ses_from_email": "noreply@mysitepage.me",
    }


def test_email_quota_defaults() -> None:
    settings = _IsolatedSettings(**_base_settings())  # type: ignore[arg-type]
    assert settings.email_daily_limit_per_user == 10
    assert settings.email_daily_global_limit == 100


def test_email_quota_rejects_non_positive_limits() -> None:
    with pytest.raises(ValidationError):
        _IsolatedSettings(
            **_base_settings(),  # type: ignore[arg-type]
            email_daily_limit_per_user=0,
        )

    with pytest.raises(ValidationError):
        _IsolatedSettings(
            **_base_settings(),  # type: ignore[arg-type]
            email_daily_global_limit=0,
        )


def test_email_quota_rejects_global_limit_lower_than_user_limit() -> None:
    with pytest.raises(ValidationError, match="EMAIL_DAILY_GLOBAL_LIMIT"):
        _IsolatedSettings(
            **_base_settings(),  # type: ignore[arg-type]
            email_daily_limit_per_user=15,
            email_daily_global_limit=10,
        )


@pytest.mark.asyncio
async def test_daily_email_quota_policy_skips_non_email_channels() -> None:
    repo = _QuotaRepoStub(user_used=999, global_used=999)
    policy = DailyEmailQuotaPolicy(per_user_limit=1, global_limit=1)

    await policy.enforce(
        repo,  # type: ignore[arg-type]
        channel=ChannelType.SMS,
        user_id=uuid4(),
        requested_deliveries=5,
    )

    assert repo.calls == []


@pytest.mark.asyncio
async def test_daily_email_quota_policy_locks_before_reading_and_calculates_utc_window() -> (
    None
):
    fixed_now = datetime(2026, 12, 3, 23, 59, 30, tzinfo=UTC)
    repo = _QuotaRepoStub(user_used=8, global_used=20)

    def clock() -> datetime:
        repo.calls.append(("clock", fixed_now))
        return fixed_now

    policy = DailyEmailQuotaPolicy(
        per_user_limit=10,
        global_limit=100,
        clock=clock,
    )
    user_id = uuid4()

    with pytest.raises(EmailQuotaExceededError) as exc_info:
        await policy.enforce(
            repo,  # type: ignore[arg-type]
            channel=ChannelType.EMAIL,
            user_id=user_id,
            requested_deliveries=3,
        )

    assert [name for name, _ in repo.calls] == ["lock", "clock", "usage"]
    assert repo.calls[2][1] == (
        ChannelType.EMAIL,
        user_id,
        datetime(2026, 12, 3, 0, 0, 0, tzinfo=UTC),
    )
    assert exc_info.value.scope == "user"
    assert exc_info.value.retry_after_seconds == 30


@pytest.mark.asyncio
async def test_daily_email_quota_policy_raises_global_scope_when_only_global_exceeded() -> (
    None
):
    fixed_now = datetime(2026, 12, 3, 12, 0, 0, tzinfo=UTC)
    repo = _QuotaRepoStub(user_used=1, global_used=99)
    policy = DailyEmailQuotaPolicy(
        per_user_limit=10,
        global_limit=100,
        clock=lambda: fixed_now,
    )

    with pytest.raises(EmailQuotaExceededError) as exc_info:
        await policy.enforce(
            repo,  # type: ignore[arg-type]
            channel=ChannelType.EMAIL,
            user_id=uuid4(),
            requested_deliveries=2,
        )

    assert exc_info.value.scope == "global"
    assert exc_info.value.used == 99
    assert exc_info.value.limit == 100
    assert exc_info.value.requested == 2
    assert exc_info.value.retry_after_seconds == 12 * 3600
