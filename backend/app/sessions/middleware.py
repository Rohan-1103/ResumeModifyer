from collections.abc import Callable
from datetime import datetime

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from app.core.config import Settings
from app.core.responses import response
from app.db.database import Database
from app.db.repositories import SessionRepository
from app.sessions.context import SessionContext
from app.sessions.cookies import clear_cookie, issue_cookie, read_token
from app.sessions.service import InvalidSession, SessionExpired, SessionService, utc_now


class SessionOwnershipMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app: ASGIApp,
        database: Database,
        settings: Settings,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        super().__init__(app)
        self.database = database
        self.settings = settings
        self.clock = clock

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        creation = path == "/api/v1/sessions" and request.method == "POST"
        if (
            not path.startswith("/api/v1/")
            or path in {"/api/v1/health", "/api/v1/ready"}
            or (path == "/api/v1/sessions" and not creation)
        ):
            return await call_next(request)
        origins = request.headers.getlist("origin")
        if (
            (origins and (len(origins) != 1 or origins[0] not in self.settings.cors_origins))
            or (request.headers.get("sec-fetch-site") == "cross-site")
            or (
                request.method not in {"GET", "HEAD", "OPTIONS"}
                and request.headers.getlist("x-resume-client") != ["web"]
            )
        ):
            return response(request, status=403, code="ACCESS_DENIED", message="Access denied.")
        try:
            token = read_token(request, self.settings)
            if token is None and not creation:
                raise InvalidSession
            committed = False
            context: SessionContext | None = None
            try:
                async with self.database.transaction() as transaction:
                    service = SessionService(
                        SessionRepository(transaction), self.settings, self.clock
                    )
                    access = (
                        await service.create() if token is None else await service.restore(token)
                    )
                    context = SessionContext(
                        access.record, transaction, access.new_token is not None
                    )
                    request.state.session_context = context
                    result = await call_next(request)
                    if result.status_code >= 400:
                        await transaction.rollback()
                committed = result.status_code < 400
            finally:
                if context is not None:
                    await context.finish(committed)
            # Commit must succeed before issuing any bearer cookie.
            if result.status_code < 400:
                if path == "/api/v1/sessions/me" and request.method == "DELETE":
                    clear_cookie(result, self.settings)
                else:
                    issue_cookie(
                        result,
                        self.settings,
                        access.new_token or token or "",
                        access.record.expires_at,
                        self.clock(),
                    )
            return result
        except (InvalidSession, SessionExpired) as exc:
            expired = isinstance(exc, SessionExpired)
            result = response(
                request,
                status=410 if expired else 401,
                code="SESSION_EXPIRED" if expired else "INVALID_SESSION",
                message="Session expired." if expired else "A valid session is required.",
            )
            clear_cookie(result, self.settings)
            return result
