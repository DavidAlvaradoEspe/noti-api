from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from noti_api.core.auth import CurrentUser
from noti_api.database.base import get_db
from noti_api.database.pagination import paginate
from noti_api.models.notification import Notification
from noti_api.schemas.common import PaginatedResponse
from noti_api.schemas.notification import (
    NotificationCreate,
    NotificationResponse,
    NotificationUpdate,
)
from noti_api.services.notification import NotificationService

router = APIRouter()


@router.get("", response_model=PaginatedResponse[NotificationResponse])
async def get_my_notifications(
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
    offset: Annotated[int, Query(ge=0, description="Items to skip")] = 0,
):
    """Retrieve all notifications sent by the current authenticated user."""
    query = (
        select(Notification)
        .options(
            selectinload(Notification.created_by),
            selectinload(Notification.deliveries),
        )
        .where(
            Notification.created_by_id == current_user.id,
            Notification.deleted_at.is_(None),
        )
        .order_by(Notification.created_at.desc())
    )

    total, notifications = await paginate(db, query, limit=limit, offset=offset)

    return PaginatedResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=notifications,
    )


@router.post(
    "",
    response_model=NotificationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_notification(
    data: NotificationCreate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create and trigger delivery of a notification to recipients."""
    service = NotificationService(db)
    return await service.create_and_send(data, user=current_user)


@router.patch("/{notification_id}", response_model=NotificationResponse)
async def update_notification(
    notification_id: UUID,
    data: NotificationUpdate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update title or content of an active notification owned by current user."""
    query = (
        select(Notification)
        .options(
            selectinload(Notification.created_by),
            selectinload(Notification.deliveries),
        )
        .where(
            Notification.id == notification_id,
            Notification.created_by_id == current_user.id,
            Notification.deleted_at.is_(None),
        )
    )
    result = await db.execute(query)
    notification = result.scalars().first()

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    # Update only permitted fields provided in the payload
    if data.title is not None:
        notification.title = data.title
    if data.content is not None:
        notification.content = data.content

    await db.commit()
    await db.refresh(notification, ["created_by", "deliveries","updated_at"])
    return notification


@router.delete("/{notification_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notification(
    notification_id: UUID,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Soft-delete an active notification owned by current user."""
    query = select(Notification).where(
        Notification.id == notification_id,
        Notification.created_by_id == current_user.id,
        Notification.deleted_at.is_(None),
    )
    result = await db.execute(query)
    notification = result.scalars().first()

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    # Trigger model encapsulation method for logical deletion
    notification.soft_delete()
    await db.commit()