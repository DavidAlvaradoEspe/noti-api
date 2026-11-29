from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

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
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a user's details (username, first_name, last_name, phone_number)."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if (
        user_update.username is not None
        and user_update.username.lower() != user.username.lower()
    ):
        result = await db.execute(
            select(User).where(
                func.lower(User.username) == user_update.username.lower(),
            ),
        )
        existing_user = result.scalars().first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already exists",
            )

    if (
        user_update.phone_number is not None
        and user_update.phone_number != user.phone_number
    ):
        result = await db.execute(
            select(User).where(User.phone_number == user_update.phone_number),
        )
        existing_phone = result.scalars().first()
        if existing_phone:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phone number already registered",
            )

    if user_update.username is not None:
        user.username = user_update.username
    if user_update.first_name is not None:
        user.first_name = user_update.first_name
    if user_update.last_name is not None:
        user.last_name = user_update.last_name
    if user_update.phone_number is not None:
        user.phone_number = user_update.phone_number

    await db.commit()
    await db.refresh(user)
    return user

@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Delete a user by id."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    await db.delete(user)
    await db.commit()
