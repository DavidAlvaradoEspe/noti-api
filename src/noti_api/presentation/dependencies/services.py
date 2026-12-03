from collections.abc import Callable
from functools import partial
from typing import Annotated

from fastapi import Depends, Request

from config import Settings, get_settings
from noti_api.application.auth.service import AuthService
from noti_api.application.notifications.channels import Channel
from noti_api.application.notifications.service import NotificationService
from noti_api.application.notifications.types import ChannelType
from noti_api.application.security.compromised_password_checker import (
    CompromisedPasswordChecker,
)
from noti_api.application.unit_of_work import UnitOfWork
from noti_api.application.users.service import UserService
from noti_api.infrastructure.channels.factory import ChannelFactory
from noti_api.infrastructure.channels.ses_email import SesEmailChannel
from noti_api.infrastructure.clients.hibp_password_checker import (
    HibpPasswordChecker,
    NoOpPasswordChecker,
)
from noti_api.infrastructure.persistence.database.base import AsyncSessionLocal
from noti_api.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from noti_api.infrastructure.security.password_hasher import PwdlibPasswordHasher
from noti_api.infrastructure.security.token_issuer import JwtTokenIssuer
from noti_api.infrastructure.security.token_verifier import JwtTokenVerifier


def get_unit_of_work_factory() -> Callable[[], UnitOfWork]:
    return partial(SqlAlchemyUnitOfWork, session_factory=AsyncSessionLocal)


def get_password_checker(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> CompromisedPasswordChecker:
    if not settings.hibp_enabled:
        return NoOpPasswordChecker()
    return HibpPasswordChecker(
        client=request.app.state.hibp_client,
        base_url=settings.hibp_base_url,
    )


def get_channel_selector(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Callable[[ChannelType], Channel]:
    def select_channel(channel_type: ChannelType) -> Channel:
        if channel_type is ChannelType.EMAIL and settings.email_provider == "ses":
            ses_client = getattr(request.app.state, "ses_client", None)
            if ses_client is None or settings.ses_from_email is None:
                raise RuntimeError(
                    "Amazon SES email provider is enabled, but SES client or "
                    "SES_FROM_EMAIL is not configured."
                )
            return SesEmailChannel(
                client=ses_client,
                from_email=settings.ses_from_email,
            )
        return ChannelFactory.get_channel(channel_type)

    return select_channel


async def get_notification_service(
    uow_factory: Annotated[Callable[[], UnitOfWork], Depends(get_unit_of_work_factory)],
    channel_selector: Annotated[
        Callable[[ChannelType], Channel], Depends(get_channel_selector)
    ],
) -> NotificationService:
    return NotificationService(
        uow_factory=uow_factory,
        channel_selector=channel_selector,
    )


async def get_user_service(
    uow_factory: Annotated[Callable[[], UnitOfWork], Depends(get_unit_of_work_factory)],
) -> UserService:
    return UserService(uow_factory=uow_factory)


async def get_auth_service(
    uow_factory: Annotated[Callable[[], UnitOfWork], Depends(get_unit_of_work_factory)],
    settings: Annotated[Settings, Depends(get_settings)],
    password_checker: Annotated[
        CompromisedPasswordChecker, Depends(get_password_checker)
    ],
) -> AuthService:
    return AuthService(
        uow_factory=uow_factory,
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
        password_checker=password_checker,
    )
