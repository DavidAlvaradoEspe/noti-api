from typing import Protocol
from uuid import UUID


class TokenIssuer(Protocol):
    def issue(self, user_id: UUID) -> str:
        ...