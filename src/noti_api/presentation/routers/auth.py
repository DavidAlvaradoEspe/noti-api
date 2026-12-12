import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from config import Settings, get_settings
from noti_api.application.auth.errors import (
    InactiveUserError,
    InvalidCredentialsError,
    WeakPasswordError,
)
from noti_api.application.auth.inputs import RegisterUserInput
from noti_api.application.auth.service import AuthService
from noti_api.application.security.password_breach_service import PasswordBreachService
from noti_api.application.users.errors import (
    EmailAlreadyExistsError,
    UsernameAlreadyExistsError,
)
from noti_api.presentation.dependencies.services import (
    get_auth_service,
    get_password_breach_service,
)
from noti_api.presentation.schemas.auth import (
    PasswordCheckRequest,
    PasswordCheckResponse,
    Token,
)
from noti_api.presentation.schemas.user import UserCreate, UserPrivate

router = APIRouter()


@router.post(
    "/register",
    response_model=UserPrivate,
    status_code=status.HTTP_201_CREATED,
)
@router.post(
    "",
    response_model=UserPrivate,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def create_user(
    user: UserCreate,
    service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    if settings.registration_invite_code is not None:
        expected_code = settings.registration_invite_code.get_secret_value()
        provided_code = (user.invite_code or "").strip()
        if not provided_code or not secrets.compare_digest(
            provided_code.encode("utf-8"),
            expected_code.encode("utf-8"),
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid or missing invite code",
            )

    input_data = RegisterUserInput(
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        email=str(user.email),
        phone_number=user.phone_number,
        password=user.password,
        is_active=user.is_active,
    )

    try:
        return await service.register_user(input_data)
    except WeakPasswordError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except UsernameAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists",
        ) from exc
    except EmailAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        ) from exc


@router.post(
    "/password-check",
    response_model=PasswordCheckResponse,
    status_code=status.HTTP_200_OK,
)
async def check_password_breach(
    payload: PasswordCheckRequest,
    response: Response,
    service: Annotated[PasswordBreachService, Depends(get_password_breach_service)],
) -> PasswordCheckResponse:
    response.headers["Cache-Control"] = "no-store"
    compromised = await service.is_compromised(payload.password)
    return PasswordCheckResponse(compromised=compromised)


@router.post("/token", response_model=Token)
@router.post("/login", response_model=Token, include_in_schema=False)
async def login_for_access_token(
    response: Response,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    try:
        access_token = await service.login(
            email=form_data.username,
            password=form_data.password,
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except InactiveUserError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account",
        ) from exc

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return Token(
        access_token=access_token,
        token_type="bearer",
    )
