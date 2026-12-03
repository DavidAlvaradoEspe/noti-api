from collections.abc import Awaitable, Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from noti_api.presentation.dependencies.services import get_database_health_checker

router = APIRouter(tags=["health"])


class LivenessResponse(BaseModel):
    status: Literal["ok"]


class ReadinessResponse(BaseModel):
    status: Literal["ok", "unavailable"]
    database: Literal["ok", "unavailable"]


_READINESS_RESPONSES: dict[int | str, dict[str, Any]] = {
    status.HTTP_503_SERVICE_UNAVAILABLE: {
        "model": ReadinessResponse,
        "description": "Database dependency is unavailable",
    }
}


@router.get("/health", response_model=LivenessResponse)
async def liveness(response: Response) -> LivenessResponse:
    response.headers["Cache-Control"] = "no-store"
    return LivenessResponse(status="ok")


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses=_READINESS_RESPONSES,
)
async def readiness(
    response: Response,
    check_database: Annotated[
        Callable[[], Awaitable[bool]], Depends(get_database_health_checker)
    ],
) -> ReadinessResponse | JSONResponse:
    if await check_database():
        response.headers["Cache-Control"] = "no-store"
        return ReadinessResponse(status="ok", database="ok")

    payload = ReadinessResponse(status="unavailable", database="unavailable")
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload.model_dump(),
        headers={"Cache-Control": "no-store"},
    )
