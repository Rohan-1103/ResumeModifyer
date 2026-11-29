"""Application factory: use uvicorn app.main:create_app --factory --no-access-log."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from app.api.v1.resumes import router as resumes_router
from app.api.v1.sessions import router as sessions_router
from app.api.v1.system import router
from app.core.config import Settings
from app.core.logging import LOGGER, configure_logging
from app.core.responses import response
from app.db.database import Database
from app.sessions.middleware import SessionOwnershipMiddleware
from app.uploads.errors import UploadError
from app.uploads.storage import LocalStorage, StorageProvider


def create_app(
    settings: Settings | None = None,
    *,
    database: Database | None = None,
    storage: StorageProvider | None = None,
) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)
    owned_database = database is None
    database = database or Database(settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            if owned_database:
                await database.close()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.app_env != "production" else None,
    )
    app.state.settings = settings
    app.state.database = database
    app.state.storage = storage or LocalStorage(
        settings.temp_storage_path, settings.max_resume_file_size_mb * 1024 * 1024
    )
    app.add_middleware(SessionOwnershipMiddleware, database=database, settings=settings)

    @app.exception_handler(UploadError)
    async def upload_error(request: Request, exc: UploadError) -> JSONResponse:
        return response(request, status=exc.status, code=exc.code, message=exc.message)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        errors = {
            400: ("INVALID_INPUT", "Invalid request."),
            401: ("INVALID_SESSION", "A valid session is required."),
            403: ("ACCESS_DENIED", "Access denied."),
            404: ("RESOURCE_NOT_FOUND", "Resource not found."),
            405: ("METHOD_NOT_ALLOWED", "Method not allowed."),
            410: ("SESSION_EXPIRED", "Session expired."),
        }
        code, message = errors.get(exc.status_code, ("REQUEST_FAILED", "Request failed."))
        return response(request, status=exc.status_code, code=code, message=message)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, _exc: RequestValidationError) -> JSONResponse:
        return response(
            request, status=422, code="INVALID_INPUT", message="Request validation failed."
        )

    @app.middleware("http")
    async def request_context(request: Request, call_next: RequestResponseEndpoint) -> Response:
        request.state.request_id = str(uuid4())
        started = perf_counter()
        try:
            result = await call_next(request)
        except Exception:  # Deliberate boundary: never expose/log arbitrary exception contents.
            LOGGER.error(
                "request_failed",
                extra={
                    "event": "request_failed",
                    "request_id": request.state.request_id,
                    "error_code": "INTERNAL_ERROR",
                },
            )
            result = response(
                request, status=500, code="INTERNAL_ERROR", message="An unexpected error occurred."
            )
        result.headers["X-Request-ID"] = request.state.request_id
        LOGGER.info(
            "request_completed",
            extra={
                "event": "request_completed",
                "request_id": request.state.request_id,
                "method": request.method,
                "status_code": result.status_code,
                "duration_ms": round((perf_counter() - started) * 1000, 3),
            },
        )
        return result

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=[
            "Content-Type",
            "X-Resume-Client",
            "X-Resume-Filename",
            "X-Expected-Resume-ID",
            "X-Confirm-Replacement",
        ],
        expose_headers=["X-Request-ID", "Content-Disposition"],
    )
    app.include_router(router, prefix="/api/v1")
    app.include_router(sessions_router, prefix="/api/v1")
    app.include_router(resumes_router, prefix="/api/v1")
    return app
