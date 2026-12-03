from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from noti_api.application.notifications.errors import EmailQuotaExceededError
from noti_api.application.notifications.inputs import CreateNotificationInput
from noti_api.application.notifications.service import NotificationService
from noti_api.presentation.dependencies.auth import CurrentUser
from noti_api.presentation.dependencies.services import get_notification_service
from noti_api.presentation.schemas.common import PaginatedResponse
from noti_api.presentation.schemas.notification import (
    NotificationCreate,
    NotificationResponse,
    NotificationUpdate,
)

router = APIRouter()


@router.get("", response_model=PaginatedResponse[NotificationResponse])
async def get_my_notifications(
    current_user: CurrentUser,
    service: Annotated[NotificationService, Depends(get_notification_service)],
    limit: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
    offset: Annotated[int, Query(ge=0, description="Items to skip")] = 0,
):
    total, notifications = await service.list_notifications(
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )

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
    service: Annotated[NotificationService, Depends(get_notification_service)],
):
    input_data = CreateNotificationInput(
        title=data.title,
        content=data.content,
        channel=data.channel,
        destinations=list(data.destinations),
    )
    try:
        return await service.create_and_send(input_data, user_id=current_user.id)
    except EmailQuotaExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc


@router.patch("/{notification_id}", response_model=NotificationResponse)
async def update_notification(
    notification_id: UUID,
    data: NotificationUpdate,
    current_user: CurrentUser,
    service: Annotated[NotificationService, Depends(get_notification_service)],
):
    notification = await service.update_notification(
        notification_id=notification_id,
        user_id=current_user.id,
        title=data.title,
        content=data.content,
    )

    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    return notification


@router.delete("/{notification_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notification(
    notification_id: UUID,
    current_user: CurrentUser,
    service: Annotated[NotificationService, Depends(get_notification_service)],
):
    success = await service.delete_notification(notification_id, current_user.id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
