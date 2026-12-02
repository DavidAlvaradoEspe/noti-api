from collections.abc import Callable

import pytest

from noti_api.application.users.inputs import NewUserData
from noti_api.infrastructure.persistence.unit_of_work import (
    SqlAlchemyUnitOfWork,
)


@pytest.mark.asyncio
async def test_commit_persists_user(
    uow_factory: Callable[[], SqlAlchemyUnitOfWork],
    new_user_data: NewUserData,
):
    async with uow_factory() as uow:
        created_user = await uow.users.create_user(new_user_data)
        await uow.commit()

    async with uow_factory() as uow:
        saved_user = await uow.users.get_user(created_user.id)

    assert saved_user is not None
    assert saved_user.id == created_user.id
    assert saved_user.username == new_user_data.username


@pytest.mark.asyncio
async def test_leaving_without_commit_rolls_back_user(
    uow_factory: Callable[[], SqlAlchemyUnitOfWork],
    new_user_data: NewUserData,
):
    async with uow_factory() as uow:
        created_user = await uow.users.create_user(new_user_data)

    async with uow_factory() as uow:
        saved_user = await uow.users.get_user(created_user.id)

    assert saved_user is None
