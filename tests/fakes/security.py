from collections.abc import Iterable

from noti_api.application.security.compromised_password_checker import (
    CompromisedPasswordChecker,
)

COMPROMISED_TEST_PASSWORDS = frozenset({"compromised-test-password"})


class FakePasswordChecker(CompromisedPasswordChecker):
    """In-memory test double for CompromisedPasswordChecker."""

    def __init__(
        self,
        compromised: Iterable[str] = COMPROMISED_TEST_PASSWORDS,
    ) -> None:
        self.compromised = frozenset(compromised)
        self.checked_passwords: list[str] = []

    async def is_compromised(self, password: str) -> bool:
        self.checked_passwords.append(password)
        return password in self.compromised
