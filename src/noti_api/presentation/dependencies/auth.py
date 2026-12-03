from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from noti_api.application.users.errors import (
    InactiveUserError,
    InvalidTokenError,
    UserNotFoundError,
)
from noti_api.application.users.results import PrivateUserResult
from noti_api.application.users.service import UserService
from noti_api.presentation.dependencies.services import get_user_service

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="v1/auth/token")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    service: Annotated[UserService, Depends(get_user_service)],
) -> PrivateUserResult:
    try:
        return await service.get_user_from_token(token)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except InactiveUserError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account",
        ) from exc


CurrentUser = Annotated[
    PrivateUserResult,
    Depends(get_current_user),
]
