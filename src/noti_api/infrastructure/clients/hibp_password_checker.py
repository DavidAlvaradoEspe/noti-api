import hashlib
import logging

import httpx

from noti_api.application.security.compromised_password_checker import (
    CompromisedPasswordChecker,
)

logger = logging.getLogger(__name__)


class NoOpPasswordChecker(CompromisedPasswordChecker):
    """Used when external compromised-password checks are disabled by config."""

    async def is_compromised(self, password: str) -> bool:
        return False


class HibpPasswordChecker(CompromisedPasswordChecker):
    """Checks passwords against Have I Been Pwned using k-anonymity."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        base_url: str,
    ) -> None:
        self._client = client
        self._base_url = base_url.rstrip("/")

    async def is_compromised(self, password: str) -> bool:
        digest = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
        prefix, suffix = digest[:5], digest[5:]

        try:
            response = await self._client.get(
                f"{self._base_url}/{prefix}",
                headers={"Add-Padding": "true"},
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning(
                "HIBP password check unavailable (%s); failing open",
                type(exc).__name__,
            )
            return False

        for line in response.text.splitlines():
            candidate_suffix, sep, count_str = line.strip().partition(":")
            if not sep:
                continue
            try:
                count = int(count_str)
            except ValueError:
                continue
            if count > 0 and candidate_suffix.upper() == suffix:
                return True

        return False
