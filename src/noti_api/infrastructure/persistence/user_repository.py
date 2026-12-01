from uuid import UUID
import sqlite3

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from noti_api.application.users.errors import (
    EmailAlreadyExistsError,
    UsernameAlreadyExistsError,
    PhoneNumberAlreadyExistsError,
)
from noti_api.application.users.inputs import UpdateUserInput, NewUserData
from noti_api.application.users.results import PublicUserResult, PrivateUserResult, UserCredentials
from noti_api.infrastructure.persistence.models.user import User
from noti_api.application.users.normalization import (
    normalize_user_identifier,
)

class SqlAlchemyUserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _flush_user_changes(self) -> None:
        try:
            await self.db.flush()
        except IntegrityError as exc:
            original = exc.orig
            if getattr(original, "sqlite_errorcode", None) != sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                raise

            errors = {
                "UNIQUE constraint failed: user.username": UsernameAlreadyExistsError,
                "UNIQUE constraint failed: user.username_key": UsernameAlreadyExistsError,
                "UNIQUE constraint failed: user.email": EmailAlreadyExistsError,
                "UNIQUE constraint failed: user.email_key": EmailAlreadyExistsError,
                "UNIQUE constraint failed: user.phone_number": PhoneNumberAlreadyExistsError,
            }
            error_type = errors.get(str(original))
            if error_type is None:
                raise
            raise error_type() from exc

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
        new_username_key = user.username_key
        if user_update.username is not None:
            new_username_key = normalize_user_identifier(
                user_update.username,
            )
            result = await self.db.execute(
                select(User.id).where(
                    User.username_key == new_username_key,
                    User.id != user_id,
                ),
            )

            if result.first() is not None:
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
            user.username_key = new_username_key
        if user_update.first_name is not None:
            user.first_name = user_update.first_name
        if user_update.last_name is not None:
            user.last_name = user_update.last_name
        if user_update.phone_number is not None:
            user.phone_number = user_update.phone_number

        await self._flush_user_changes()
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

    async def create_user(
        self,
        data: NewUserData,
    ) -> PrivateUserResult:
        user = User(
            username=data.username,
            username_key=normalize_user_identifier(data.username),
            first_name=data.first_name,
            last_name=data.last_name,
            email=data.email,
            email_key=normalize_user_identifier(data.email),
            phone_number=data.phone_number,
            is_active=data.is_active,
            _password_hash=data.password_hash,
        )
        self.db.add(user)
        await self._flush_user_changes()

        return PrivateUserResult(
            id=user.id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            email=user.email,
            phone_number=user.phone_number,
            is_active=user.is_active,
        )

    async def username_exists(self, username: str) -> bool:
        query = select(User.id).where(
            User.username_key == normalize_user_identifier(username),
        )
        result = await self.db.execute(query)
        return result.first() is not None

    async def email_exists(self, email: str) -> bool:
        query = select(User.id).where(
            User.email_key == normalize_user_identifier(email),
        )
        result = await self.db.execute(query)
        return result.first() is not None

    async def phone_number_exists(self, phone_number: str) -> bool:
        query = select(User.id).where(User.phone_number == phone_number)
        result = await self.db.execute(query)
        return result.first() is not None

    async def get_credentials_by_email(
            self,
            email: str,
    ) -> UserCredentials | None:
        query = select(User).where(
            User.email_key == normalize_user_identifier(email),
        )
        result = await self.db.execute(query)
        user = result.scalars().first()

        if user is None:
            return None

        return UserCredentials(
            id=user.id,
            password_hash=user.password_hash,
            is_active=user.is_active,
        )

    async def get_private_by_id(
            self,
            user_id: UUID,
    ) -> PrivateUserResult | None:
        query = select(User).where(User.id == user_id)
        result = await self.db.execute(query)
        user = result.scalars().first()

        if user is None:
            return None

        return PrivateUserResult(
            id=user.id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            email=user.email,
            phone_number=user.phone_number,
            is_active=user.is_active,
        )
