from typing import Protocol
from uuid import UUID

from noti_api.application.results import UserPublicResult


class UserRepository(Protocol):

    async def get_user(
            self,
            user_id: UUID,
    ) -> UserPublicResult | None:
        ...