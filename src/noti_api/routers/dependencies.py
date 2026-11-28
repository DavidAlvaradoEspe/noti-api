from noti_api.application.notification_service import NotificationService
from noti_api.infrastructure.channels.factory import ChannelFactory

from noti_api.application.unit_of_work import UnitOfWork
from noti_api.database.base import AsyncSessionLocal
from noti_api.infrastructure.unit_of_work import SqlAlchemyUnitOfWork

async def get_notification_service() -> NotificationService:
    return NotificationService(
        uow_factory=get_unit_of_work,
        channel_selector=ChannelFactory.get_channel,
    )

def get_unit_of_work() -> UnitOfWork:
    return SqlAlchemyUnitOfWork(
        session_factory=AsyncSessionLocal,
    )