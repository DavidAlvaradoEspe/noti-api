from collections.abc import Callable
from uuid import UUID

from noti_api.application.unit_of_work import UnitOfWork
from noti_api.application.users.errors import (
    PhoneNumberAlreadyExistsError,
    UsernameAlreadyExistsError,
)
from noti_api.application.users.inputs import UpdateUserInput
from noti_api.application.users.results import PrivateUserResult, PublicUserResult


class UserService:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
    ) -> None:
        self.uow_factory = uow_factory

    async def get_user(self, user_id: UUID) -> PublicUserResult | None:
        async with self.uow_factory() as work:
            return await work.users.get_user(user_id=user_id)

    async def update_user(
        self, user_id: UUID, user_update: UpdateUserInput
    ) -> PrivateUserResult | None:
        async with self.uow_factory() as work:
            if await work.users.get_private_by_id(user_id) is None:
                return None

            if user_update.username is not None and await work.users.username_exists(
                user_update.username,
                exclude_user_id=user_id,
            ):
                raise UsernameAlreadyExistsError()

            if (
                user_update.phone_number is not None
                and await work.users.phone_number_exists(
                    user_update.phone_number,
                    exclude_user_id=user_id,
                )
            ):
                raise PhoneNumberAlreadyExistsError()

            user = await work.users.update_user(
                user_id=user_id, user_update=user_update
            )
            if user is not None:
                await work.commit()
            return user

    async def deactivate_user(
        self,
        user_id: UUID,
    ) -> bool:
        async with self.uow_factory() as work:
            success = await work.users.deactivate_user(user_id=user_id)
            if success:
                await work.commit()
            return success
