from datetime import datetime

from fastapi import Request
from starlette.responses import Response

from app.core.config import Settings
from app.sessions.service import InvalidSession


def read_token(request: Request, settings: Settings) -> str | None:
    count = sum(
        part.strip().partition("=")[0] == settings.session_cookie_name
        for header in request.headers.getlist("cookie")
        for part in header.split(";")
    )
    if count > 1:
        raise InvalidSession
    token = request.cookies.get(settings.session_cookie_name)
    if count and token is None:
        raise InvalidSession
    return token


def issue_cookie(
    response: Response, settings: Settings, token: str, expires_at: datetime, now: datetime
) -> None:
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=max(0, int((expires_at - now).total_seconds())),
        expires=expires_at,
        path="/",
        secure=settings.secure_cookie,
        httponly=True,
        samesite="lax",
    )


def clear_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        secure=settings.secure_cookie,
        httponly=True,
        samesite="lax",
    )
