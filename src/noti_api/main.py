from contextlib import asynccontextmanager
from fastapi import FastAPI

from noti_api.database.base import Base, engine
import noti_api.models.user
import noti_api.models.notification
import noti_api.models.notification_delivery
from noti_api.routers.auth import router as auth_router
from noti_api.routers.notification import router as notification_router
from noti_api.routers.user import router as user_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(title="Noti API", lifespan=lifespan)

app.include_router(auth_router, prefix="/auth", tags=["auth"])
app.include_router(user_router, prefix="/users", tags=["users"])
app.include_router(notification_router, prefix="/notifications", tags=["notifications"])