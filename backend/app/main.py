"""Application factory: use uvicorn app.main:create_app --factory --no-access-log."""

from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from app.api.v1.system import router
from app.core.config import Settings
from app.core.logging import LOGGER, configure_logging
from app.core.responses import response


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.app_env != "production" else None,
    )
    app.state.settings = settings

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        errors = {
            400: ("INVALID_INPUT", "Invalid request."),
            401: ("INVALID_SESSION", "A valid session is required."),
            403: ("ACCESS_DENIED", "Access denied."),
            404: ("RESOURCE_NOT_FOUND", "Resource not found."),
            405: ("METHOD_NOT_ALLOWED", "Method not allowed."),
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
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["Content-Type"],
        expose_headers=["X-Request-ID"],
    )
    app.include_router(router, prefix="/api/v1")
    return app
