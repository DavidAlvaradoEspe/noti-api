from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from noti_api.application.errors import UsernameAlreadyExistsError, PhoneNumberAlreadyExistsError
from noti_api.application.inputs import UpdateUserInput
from noti_api.application.user_service import UserService
from noti_api.core.auth import CurrentUser
from noti_api.database.base import get_db
from noti_api.models.user import User
from noti_api.routers.dependencies import get_user_service
from noti_api.schemas.user import UserPrivate, UserPublic, UserUpdate

router = APIRouter()


@router.get("/me", response_model=UserPrivate)
async def get_current_user_profile(
    current_user: CurrentUser,
):
    """Get profile of the currently authenticated user."""
    return current_user


@router.get("/{user_id}", response_model=UserPublic)
async def get_user(
    user_id: UUID,
    service: Annotated[
        UserService, Depends(get_user_service)
    ],
):
    user = await service.get_user(
        user_id=user_id,
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user



@router.patch("/{user_id}", response_model=UserPrivate)
async def update_user(
    user_id: UUID,
    user_update: UserUpdate,
    current_user: CurrentUser,
    service: Annotated[
        UserService, Depends(get_user_service)
    ],
):
    if user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only manage your own account",
        )

    input_data = UpdateUserInput(
        username=user_update.username,
        first_name=user_update.first_name,
        last_name=user_update.last_name,
        phone_number=user_update.phone_number,
    )

    try:
        user = await service.update_user(
            user_id=user_id,
            user_update=input_data,
        )
    except UsernameAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists",
        ) from exc
    except PhoneNumberAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Phone number already registered",
        ) from exc

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return user

@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: UUID,
    current_user: CurrentUser,
    service: Annotated[
         UserService, Depends(get_user_service)
    ],
):
    if user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only manage your own account",
        )

    success = await service.deactivate_user(user_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
