from noti_api.application.notifications.service import NotificationService
from noti_api.application.users.service import UserService
from noti_api.infrastructure.channels.factory import ChannelFactory

from noti_api.application.unit_of_work import UnitOfWork
from noti_api.infrastructure.persistence.database.base import AsyncSessionLocal
from noti_api.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from noti_api.infrastructure.security.password_hasher import PwdlibPasswordHasher
from config import settings
from noti_api.infrastructure.security.token_issuer import JwtTokenIssuer
from noti_api.infrastructure.security.token_verifier import JwtTokenVerifier

async def get_notification_service() -> NotificationService:
    return NotificationService(
        uow_factory=get_unit_of_work,
        channel_selector=ChannelFactory.get_channel,
    )

async def get_user_service() -> UserService:
    return UserService(
        uow_factory=get_unit_of_work,
        password_hasher=PwdlibPasswordHasher(),
        token_issuer=JwtTokenIssuer(
            secret_key=settings.secret_key.get_secret_value(),
            algorithm=settings.algorithm,
            expire_minutes=settings.access_token_expire_minutes,
        ),
        token_verifier=JwtTokenVerifier(
            secret_key=settings.secret_key.get_secret_value(),
            algorithm=settings.algorithm,
        ),
    )

def get_unit_of_work() -> UnitOfWork:
    return SqlAlchemyUnitOfWork(
        session_factory=AsyncSessionLocal,
    )