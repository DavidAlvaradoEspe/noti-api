from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

import noti_api.infrastructure.persistence.models.notification
import noti_api.infrastructure.persistence.models.notification_delivery
import noti_api.infrastructure.persistence.models.user
from config import get_settings
from noti_api.infrastructure.persistence.database.base import configure_database
from noti_api.presentation.routers.auth import router as auth_router
from noti_api.presentation.routers.notification import router as notification_router
from noti_api.presentation.routers.user import router as user_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = configure_database(get_settings().database_url)
    # Schema changes are applied explicitly with Alembic before starting the API.
    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(title="Noti API", lifespan=lifespan)

v1_router = APIRouter(prefix="/v1")
v1_router.include_router(auth_router, prefix="/auth", tags=["auth"])
v1_router.include_router(user_router, prefix="/users", tags=["users"])
v1_router.include_router(
    notification_router, prefix="/notifications", tags=["notifications"]
)

app.include_router(v1_router)
