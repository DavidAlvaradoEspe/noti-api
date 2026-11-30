from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from noti_api.application.errors import UsernameAlreadyExistsError, PhoneNumberAlreadyExistsError
from noti_api.application.inputs import UpdateUserInput
from noti_api.application.results import PublicUserResult, PrivateUserResult
from noti_api.models.user import User


class SqlAlchemyUserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user(
            self,
            user_id: UUID
    ) -> PublicUserResult | None:
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalars().first()
        if not user:
            return None
        return PublicUserResult(
            id=user.id,
            username=user.username
        )

    async def update_user(
            self,
            user_id: UUID,
            user_update: UpdateUserInput
    ) -> PrivateUserResult | None:

        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalars().first()
        if not user:
            return None
        if (
                user_update.username is not None
                and user_update.username.lower() != user.username.lower()
        ):
            result = await self.db.execute(
                select(User).where(
                    func.lower(User.username) == user_update.username.lower(),
                ),
            )
            existing_user = result.scalars().first()
            if existing_user:
                raise UsernameAlreadyExistsError()

        if (
                user_update.phone_number is not None
                and user_update.phone_number != user.phone_number
        ):
            result = await self.db.execute(
                select(User).where(User.phone_number == user_update.phone_number),
            )
            existing_phone = result.scalars().first()
            if existing_phone:
                raise PhoneNumberAlreadyExistsError()

        if user_update.username is not None:
            user.username = user_update.username
        if user_update.first_name is not None:
            user.first_name = user_update.first_name
        if user_update.last_name is not None:
            user.last_name = user_update.last_name
        if user_update.phone_number is not None:
            user.phone_number = user_update.phone_number

        await self.db.flush()
        await self.db.refresh(user)

        return PrivateUserResult(
            id=user.id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            email=user.email,
            phone_number=user.phone_number,
            is_active=user.is_active,
        )


    async def deactivate_user(
            self,
            user_id: UUID
    ) -> bool:
        result = await self.db.execute(
            select(User).where(
                User.id == user_id,
                User.is_active.is_(True),
            ))
        user = result.scalars().first()
        if not user:
            return False
        user.deactivate()
        await self.db.flush()
        await self.db.refresh(user)
        return True
