from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from noti_api.application.results import UserPublicResult
from noti_api.models.user import User


class SqlAlchemyUserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user(
            self,
            user_id: UUID
    ) -> UserPublicResult | None:
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalars().first()
        if not user:
            return None
        return UserPublicResult(
            id=user.id,
            username=user.username
        )

