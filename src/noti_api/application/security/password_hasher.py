from typing import Protocol


class PasswordHasher(Protocol):
    def verify_dummy(self, plain_password: str) -> None: ...

    def hash(self, plain_password: str) -> str: ...

    def verify(
        self,
        plain_password: str,
        hashed_password: str,
    ) -> bool: ...
