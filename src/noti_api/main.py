from contextlib import asynccontextmanager
from fastapi import FastAPI, APIRouter

from noti_api.infrastructure.persistence.database.base import Base, engine
import noti_api.infrastructure.persistence.models.user
import noti_api.infrastructure.persistence.models.notification
import noti_api.infrastructure.persistence.models.notification_delivery
from noti_api.presentation.routers.auth import router as auth_router
from noti_api.presentation.routers.notification import router as notification_router
from noti_api.presentation.routers.user import router as user_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(title="Noti API", lifespan=lifespan)

v1_router = APIRouter(prefix="/v1")
v1_router.include_router(auth_router, prefix="/auth", tags=["auth"])
v1_router.include_router(user_router, prefix="/users", tags=["users"])
v1_router.include_router(notification_router, prefix="/notifications", tags=["notifications"])

app.include_router(v1_router)
