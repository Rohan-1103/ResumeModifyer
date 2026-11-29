from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.core.readiness import database_ready
from app.core.responses import response

router = APIRouter(tags=["system"])


@router.get("/health")
async def health(request: Request) -> JSONResponse:
    return response(request, data={"status": "ok", "service": "ResumeModifier"})


@router.get("/ready")
async def ready(
    request: Request, available: Annotated[bool, Depends(database_ready)]
) -> JSONResponse:
    if not available:
        return response(
            request,
            status=503,
            code="SERVICE_UNAVAILABLE",
            message="Database is not ready.",
            details={"database": "unavailable"},
        )
    return response(request, data={"status": "ready", "checks": {"database": "ok"}})
