from typing import Protocol
from uuid import UUID

from noti_api.application.inputs import UpdateUserInput, NewUserData
from noti_api.application.results import PublicUserResult, PrivateUserResult


class UserRepository(Protocol):

    async def get_user(
            self,
            user_id: UUID,
    ) -> PublicUserResult | None:
        ...

    async def update_user(
            self,
            user_id: UUID,
            user_update: UpdateUserInput
    ) -> PrivateUserResult | None:
        ...

    async def deactivate_user(
            self,
            user_id: UUID,
    ) -> bool:
        ...

    async def create_user(
            self,
            data: NewUserData,
    ) -> PrivateUserResult:
        ...

    async def username_exists(self, username: str) -> bool:
        ...

    async def email_exists(self, email: str) -> bool:
        ...