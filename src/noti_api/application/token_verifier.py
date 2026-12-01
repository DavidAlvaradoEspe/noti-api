from typing import Protocol
from uuid import UUID


class TokenVerifier(Protocol):
    def verify(self, token: str) -> UUID | None:
        ...