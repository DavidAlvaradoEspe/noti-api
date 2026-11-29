from uuid import UUID

from noti_api.application.results import UserPublicResult
from noti_api.application.user_repository import UserRepository


class UserService:
    def __init__(
            self,
            repository: UserRepository
    ) -> None:
        self.repository = repository

    async def get_user(
            self,
            user_id: UUID
    ) -> UserPublicResult | None:
        return await self.repository.get_user(
            user_id=user_id)