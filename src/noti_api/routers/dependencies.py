from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from noti_api.database.base import get_db
from noti_api.infrastructure.notification_repository import (
    SqlAlchemyNotificationRepository,
)
from noti_api.services.notification import NotificationService


async def get_notification_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NotificationService:
    repository = SqlAlchemyNotificationRepository(db)
    return NotificationService(db=db, repository=repository)