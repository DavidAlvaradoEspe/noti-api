from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, FastAPI

import noti_api.infrastructure.persistence.models.notification
import noti_api.infrastructure.persistence.models.notification_delivery
import noti_api.infrastructure.persistence.models.user
from config import get_settings
from noti_api.infrastructure.channels.ses_email import create_ses_client
from noti_api.infrastructure.persistence.database.base import configure_database
from noti_api.presentation.routers.auth import router as auth_router
from noti_api.presentation.routers.notification import router as notification_router
from noti_api.presentation.routers.user import router as user_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    engine = configure_database(settings.database_url)
    # Schema changes are applied explicitly with Alembic before starting the API.
    hibp_client = (
        httpx.AsyncClient(
            timeout=settings.hibp_timeout_seconds,
            headers={"User-Agent": "noti-api"},
        )
        if settings.hibp_enabled
        else None
    )
    ses_client = (
        create_ses_client(
            region_name=settings.aws_region,
            profile_name=settings.aws_profile,
            timeout_seconds=settings.ses_timeout_seconds,
        )
        if settings.email_provider == "ses"
        else None
    )
    app.state.hibp_client = hibp_client
    app.state.ses_client = ses_client
    try:
        yield
    finally:
        if ses_client is not None:
            ses_client.close()
        if hibp_client is not None:
            await hibp_client.aclose()
        await engine.dispose()


app = FastAPI(title="Noti API", lifespan=lifespan)

v1_router = APIRouter(prefix="/v1")
v1_router.include_router(auth_router, prefix="/auth", tags=["auth"])
v1_router.include_router(user_router, prefix="/users", tags=["users"])
v1_router.include_router(
    notification_router, prefix="/notifications", tags=["notifications"]
)

app.include_router(v1_router)
