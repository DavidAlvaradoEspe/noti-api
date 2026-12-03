from noti_api.application.security.compromised_password_checker import (
    CompromisedPasswordChecker,
)


class PasswordBreachService:
    """Application service for non-blocking password breach checks (e.g. HIBP)."""

    def __init__(self, password_checker: CompromisedPasswordChecker) -> None:
        self.password_checker = password_checker

    async def is_compromised(self, password: str) -> bool:
        return await self.password_checker.is_compromised(password)
