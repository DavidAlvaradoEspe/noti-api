from collections.abc import Sequence
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

import noti_api.infrastructure.persistence.models.notification
import noti_api.infrastructure.persistence.models.notification_delivery
import noti_api.infrastructure.persistence.models.user
from config import get_cors_settings, get_settings, parse_cors_allowed_origins
from noti_api.infrastructure.channels.ses_email import create_ses_client
from noti_api.infrastructure.persistence.database.base import configure_database
from noti_api.presentation.routers.auth import router as auth_router
from noti_api.presentation.routers.health import router as health_router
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
    ses_client = create_ses_client(
        region_name=settings.aws_region,
        profile_name=settings.aws_profile,
        timeout_seconds=settings.ses_timeout_seconds,
    )
    app.state.hibp_client = hibp_client
    app.state.ses_client = ses_client
    try:
        yield
    finally:
        ses_client.close()
        if hibp_client is not None:
            await hibp_client.aclose()
        await engine.dispose()


def create_app(cors_allowed_origins: Sequence[str] | None = None) -> FastAPI:
    origins = (
        list(get_cors_settings().cors_allowed_origins)
        if cors_allowed_origins is None
        else parse_cors_allowed_origins(list(cors_allowed_origins))
    )

    fastapi_app = FastAPI(title="Noti API", lifespan=lifespan)
    # noinspection PyTypeChecker
    fastapi_app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Retry-After"],
    )

    fastapi_app.include_router(health_router)

    v1_router = APIRouter(prefix="/v1")
    v1_router.include_router(auth_router, prefix="/auth", tags=["auth"])
    v1_router.include_router(user_router, prefix="/users", tags=["users"])
    v1_router.include_router(
        notification_router, prefix="/notifications", tags=["notifications"]
    )

    fastapi_app.include_router(v1_router)
    return fastapi_app


app = create_app()
