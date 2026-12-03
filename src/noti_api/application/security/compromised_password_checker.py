from typing import Protocol


class CompromisedPasswordChecker(Protocol):
    async def is_compromised(self, password: str) -> bool: ...
