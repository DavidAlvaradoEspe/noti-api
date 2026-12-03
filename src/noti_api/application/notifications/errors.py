from typing import Literal


class EmailQuotaExceededError(Exception):
    """Raised when sending email deliveries would exceed the daily UTC quota."""

    def __init__(
        self,
        *,
        scope: Literal["user", "global"],
        limit: int,
        used: int,
        requested: int,
        retry_after_seconds: int,
    ) -> None:
        self.scope = scope
        self.limit = limit
        self.used = used
        self.requested = requested
        self.retry_after_seconds = retry_after_seconds
        if scope == "user":
            message = (
                f"Daily email limit per user exceeded "
                f"({used}/{limit} used, {requested} requested)."
            )
        else:
            message = (
                f"Daily global email limit exceeded "
                f"({used}/{limit} used, {requested} requested)."
            )
        super().__init__(message)
