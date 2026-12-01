from noti_api.application.notification_service import NotificationService
from noti_api.application.user_service import UserService
from noti_api.infrastructure.channels.factory import ChannelFactory

from noti_api.application.unit_of_work import UnitOfWork
from noti_api.database.base import AsyncSessionLocal
from noti_api.infrastructure.unit_of_work import SqlAlchemyUnitOfWork
from noti_api.infrastructure.password_hasher import PwdlibPasswordHasher

async def get_notification_service() -> NotificationService:
    return NotificationService(
        uow_factory=get_unit_of_work,
        channel_selector=ChannelFactory.get_channel,
    )

async def get_user_service() -> UserService:
    return UserService(
        uow_factory=get_unit_of_work,
        password_hasher=PwdlibPasswordHasher(),
    )


def get_unit_of_work() -> UnitOfWork:
    return SqlAlchemyUnitOfWork(
        session_factory=AsyncSessionLocal,
    )