from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from noti_api.application.users.errors import (
    EmailAlreadyExistsError,
    PhoneNumberAlreadyExistsError,
    UsernameAlreadyExistsError,
)
from noti_api.application.users.inputs import NewUserData, UpdateUserInput
from noti_api.application.users.normalization import (
    normalize_user_identifier,
)
from noti_api.application.users.results import (
    PrivateUserResult,
    PublicUserResult,
    UserCredentials,
)
from noti_api.infrastructure.persistence.models.user import User

_PG_UNIQUE_VIOLATION_SQLSTATE = "23505"
_UNIQUE_CONSTRAINT_ERRORS: dict[str, type[Exception]] = {
    "uq_user_username_key": UsernameAlreadyExistsError,
    "uq_user_email_key": EmailAlreadyExistsError,
    "user_phone_number_key": PhoneNumberAlreadyExistsError,
    "uq_user_phone_number": PhoneNumberAlreadyExistsError,
}


class SqlAlchemyUserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _flush_user_changes(self) -> None:
        try:
            await self.db.flush()
        except IntegrityError as exc:
            original = exc.orig
            cause = getattr(original, "__cause__", None)
            sqlstate = getattr(original, "sqlstate", None) or getattr(
                cause, "sqlstate", None
            )
            if sqlstate != _PG_UNIQUE_VIOLATION_SQLSTATE:
                raise

            constraint_name = getattr(cause, "constraint_name", None) or getattr(
                original, "constraint_name", None
            )
            error_type = (
                _UNIQUE_CONSTRAINT_ERRORS.get(constraint_name)
                if isinstance(constraint_name, str)
                else None
            )
            if error_type is None:
                raise
            raise error_type() from exc

    async def get_user(self, user_id: UUID) -> PublicUserResult | None:
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalars().first()
        if not user:
            return None
        return PublicUserResult(id=user.id, username=user.username)

    async def update_user(
        self, user_id: UUID, user_update: UpdateUserInput
    ) -> PrivateUserResult | None:

        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalars().first()
        if not user:
            return None
        if user_update.username is not None:
            user.username = user_update.username
            user.username_key = normalize_user_identifier(user_update.username)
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

    async def deactivate_user(self, user_id: UUID) -> bool:
        result = await self.db.execute(
            select(User).where(
                User.id == user_id,
                User.is_active.is_(True),
            )
        )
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

    async def username_exists(
        self,
        username: str,
        *,
        exclude_user_id: UUID | None = None,
    ) -> bool:
        query = select(User.id).where(
            User.username_key == normalize_user_identifier(username),
        )
        if exclude_user_id is not None:
            query = query.where(User.id != exclude_user_id)
        result = await self.db.execute(query)
        return result.first() is not None

    async def email_exists(self, email: str) -> bool:
        query = select(User.id).where(
            User.email_key == normalize_user_identifier(email),
        )
        result = await self.db.execute(query)
        return result.first() is not None

    async def phone_number_exists(
        self,
        phone_number: str,
        *,
        exclude_user_id: UUID | None = None,
    ) -> bool:
        query = select(User.id).where(User.phone_number == phone_number)
        if exclude_user_id is not None:
            query = query.where(User.id != exclude_user_id)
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
