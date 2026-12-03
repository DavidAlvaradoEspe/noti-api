import math
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from noti_api.application.notifications.errors import EmailQuotaExceededError
from noti_api.application.notifications.repository import NotificationRepository
from noti_api.application.notifications.types import ChannelType


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ChannelQuotaPolicy(Protocol):
    """Policy interface for enforcing delivery quotas before reserving notifications."""

    async def enforce(
        self,
        repository: NotificationRepository,
        *,
        channel: ChannelType,
        user_id: UUID,
        requested_deliveries: int,
    ) -> None: ...


class DailyEmailQuotaPolicy:
    """Enforces per-user and global UTC daily delivery limits for EMAIL notifications."""

    def __init__(
        self,
        *,
        per_user_limit: int = 10,
        global_limit: int = 100,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        if per_user_limit < 1 or global_limit < 1:
            raise ValueError("Daily email quota limits must be positive integers.")
        if global_limit < per_user_limit:
            raise ValueError(
                "Global daily email limit must be greater than or equal to per-user limit."
            )
        self.per_user_limit = per_user_limit
        self.global_limit = global_limit
        self._clock = clock

    async def enforce(
        self,
        repository: NotificationRepository,
        *,
        channel: ChannelType,
        user_id: UUID,
        requested_deliveries: int,
    ) -> None:
        if channel is not ChannelType.EMAIL:
            return

        await repository.acquire_channel_quota_lock(channel)
        day_start, retry_after_seconds = self._utc_day_window()

        user_used, global_used = await repository.get_daily_delivery_usage(
            channel=channel,
            user_id=user_id,
            since=day_start,
        )

        if user_used + requested_deliveries > self.per_user_limit:
            raise EmailQuotaExceededError(
                scope="user",
                limit=self.per_user_limit,
                used=user_used,
                requested=requested_deliveries,
                retry_after_seconds=retry_after_seconds,
            )

        if global_used + requested_deliveries > self.global_limit:
            raise EmailQuotaExceededError(
                scope="global",
                limit=self.global_limit,
                used=global_used,
                requested=requested_deliveries,
                retry_after_seconds=retry_after_seconds,
            )

    def _utc_day_window(self) -> tuple[datetime, int]:
        now = self._clock().astimezone(UTC)
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        next_day_start = day_start + timedelta(days=1)
        retry_after_seconds = max(1, math.ceil((next_day_start - now).total_seconds()))
        return day_start, retry_after_seconds
