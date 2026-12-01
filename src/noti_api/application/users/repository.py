from typing import Protocol
from uuid import UUID

from noti_api.application.users.inputs import UpdateUserInput, NewUserData
from noti_api.application.users.results import PublicUserResult, PrivateUserResult, UserCredentials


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

    async def username_exists(
        self,
        username: str,
        *,
        exclude_user_id: UUID | None = None,
    ) -> bool:
        ...

    async def email_exists(self, email: str) -> bool:
        ...

    async def phone_number_exists(
        self,
        phone_number: str,
        *,
        exclude_user_id: UUID | None = None,
    ) -> bool:
        ...

    async def get_credentials_by_email(
            self,
            email: str,
    ) -> UserCredentials | None:
        ...

    async def get_private_by_id(
            self,
            user_id: UUID,
    ) -> PrivateUserResult | None:
        ...
