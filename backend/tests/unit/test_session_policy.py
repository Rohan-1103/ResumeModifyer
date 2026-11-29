import re
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import Settings
from app.db.models import Session
from app.sessions.context import SessionContext, session_context
from app.sessions.cookies import clear_cookie, issue_cookie, read_token
from app.sessions.service import InvalidSession, SessionExpired, SessionService, hash_token

pytestmark = pytest.mark.unit
NOW = datetime(2026, 11, 29, tzinfo=UTC)
TOKEN = "a" * 43


def request(headers=()):
    return Request({"type": "http", "headers": list(headers)})


def record(**values):
    return Session(
        **{
            "id": uuid4(),
            "token_hash": hash_token(TOKEN),
            "created_at": NOW,
            "last_activity_at": NOW,
            "expires_at": NOW + timedelta(hours=24),
            "status": "active",
            **values,
        }
    )


@pytest.mark.asyncio
async def test_U03_T01_T06_create_entropy_hash_and_private_repr(settings):
    repo = AsyncMock()
    repo.add.side_effect = lambda value: value
    service = SessionService(repo, settings, lambda: NOW)
    results = [await service.create() for _ in range(100)]
    assert len({r.new_token for r in results}) == 100
    for result in results:
        assert re.fullmatch(r"[A-Za-z0-9_-]{43}", result.new_token)
        assert result.record.token_hash == hash_token(result.new_token)
        assert result.new_token not in repr(result)
        assert result.record.expires_at == NOW + timedelta(hours=24)


@pytest.mark.asyncio
@pytest.mark.parametrize("offset,last,expected", [(12, 0, 36), (71, 70, 72), (-1, 0, 24)])
async def test_U03_T02_T05_activity_absolute_cap_and_clock_regression(
    settings, offset, last, expected
):
    item = record(
        last_activity_at=NOW + timedelta(hours=last), expires_at=NOW + timedelta(hours=last + 24)
    )
    repo = AsyncMock()
    repo.find_locked.return_value = item
    service = SessionService(repo, settings, lambda: NOW + timedelta(hours=offset))
    access = await service.restore(TOKEN)
    assert access.record is item and access.new_token is None
    assert item.expires_at == NOW + timedelta(hours=expected)
    assert item.last_activity_at == NOW + timedelta(hours=max(last, offset))
    repo.find_locked.assert_awaited_once_with(hash_token(TOKEN))
    repo.flush.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "token", ["", "short", "a" * 44, "a" * 42 + "!", "\u00e9" * 43, "' OR 1=1 --"]
)
async def test_U03_T03_malformed_token_never_queries_storage(settings, token):
    repo = AsyncMock()
    with pytest.raises(InvalidSession):
        await SessionService(repo, settings).restore(token)
    repo.find_locked.assert_not_awaited()


@pytest.mark.asyncio
async def test_U03_T03_unknown_hash_rejected(settings):
    repo = AsyncMock()
    repo.find_locked.return_value = None
    with pytest.raises(InvalidSession):
        await SessionService(repo, settings).restore(TOKEN)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changes,now",
    [
        ({}, NOW + timedelta(hours=24)),
        ({"expires_at": NOW + timedelta(hours=1)}, NOW + timedelta(hours=1)),
        (
            {
                "last_activity_at": NOW + timedelta(hours=71),
                "expires_at": NOW + timedelta(hours=95),
            },
            NOW + timedelta(hours=72),
        ),
        ({"status": "expired"}, NOW),
        ({"status": "deleted"}, NOW),
    ],
)
async def test_U03_T04_exact_idle_absolute_and_status_expiry(settings, changes, now):
    repo = AsyncMock()
    repo.find_locked.return_value = record(**changes)
    with pytest.raises(SessionExpired):
        await SessionService(repo, settings, lambda: now).restore(TOKEN)
    repo.flush.assert_not_awaited()


@pytest.mark.parametrize("production", [False, True])
def test_U03_T07_cookie_security_lifetime_and_clear(settings, production):
    policy = settings.model_copy(update={"app_env": "production" if production else "test"})
    result = Response()
    issue_cookie(result, policy, TOKEN, NOW + timedelta(seconds=10.9), NOW)
    cookie = result.headers["set-cookie"]
    for value in ["HttpOnly", "SameSite=lax", "Path=/", "Max-Age=10", "expires="]:
        assert value in cookie
    assert ("Secure" in cookie) == production and "Domain=" not in cookie
    cleared = Response()
    clear_cookie(cleared, policy)
    assert "Max-Age=0" in cleared.headers["set-cookie"]
    assert "HttpOnly" in cleared.headers["set-cookie"]
    assert ("Secure" in cleared.headers["set-cookie"]) == production
    expired = Response()
    issue_cookie(expired, policy, TOKEN, NOW - timedelta(seconds=1), NOW)
    assert "Max-Age=0" in expired.headers["set-cookie"]


def test_cookie_duplicate_and_empty_parsing(settings):
    assert read_token(request(), settings) is None
    assert read_token(request([(b"cookie", f"resume_session={TOKEN}".encode())]), settings) == TOKEN
    with pytest.raises(InvalidSession):
        read_token(
            request([(b"cookie", f"resume_session={TOKEN}; resume_session={TOKEN}".encode())]),
            settings,
        )
    with pytest.raises(InvalidSession):
        read_token(request([(b"cookie", b"resume_session")]), settings)


@pytest.mark.parametrize(
    "changes",
    [
        {"session_inactivity_ttl_hours": 0},
        {"session_absolute_ttl_hours": -1},
        {"session_inactivity_ttl_hours": 73},
        {"session_cookie_name": "unsafe; cookie"},
        {"session_cookie_name": "__Host-resume"},
    ],
)
def test_session_settings_reject_invalid_policy(settings, changes):
    values = settings.model_dump()
    values.update(changes)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **values)


def test_production_secure_cannot_be_disabled(settings):
    values = settings.model_dump()
    values.update(
        app_env="production",
        allowed_origins="https://app.example.test",
        session_cookie_name="__Host-resume",
        session_cookie_secure=False,
    )
    assert Settings(_env_file=None, **values).secure_cookie is True


def test_U03_T08_context_requires_server_authentication():
    with pytest.raises(HTTPException) as error:
        session_context(request())
    assert error.value.status_code == 401
    context = SessionContext(record(), AsyncMock(), False)
    context.require_owned(context.record.id)
    with pytest.raises(HTTPException) as error:
        context.require_owned(uuid4())
    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_app_lifespan_disposes_only_owned_engine(settings):
    from app.db.database import Database
    from app.main import create_app

    app = create_app(settings)
    app.state.database.close = AsyncMock()
    async with app.router.lifespan_context(app):
        pass
    app.state.database.close.assert_awaited_once()
    borrowed = Database(settings)
    borrowed.close = AsyncMock()
    app = create_app(settings, database=borrowed)
    async with app.router.lifespan_context(app):
        pass
    borrowed.close.assert_not_awaited()


@pytest.mark.asyncio
async def test_failed_file_effect_does_not_expose_private_exception(monkeypatch):
    import logging
    from io import StringIO

    from app.core.logging import LOGGER, JsonFormatter

    stream = StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    monkeypatch.setattr(LOGGER, "handlers", [handler])

    async def failed():
        raise OSError("private-storage-path")

    context = SessionContext(record(), AsyncMock(), False)
    context.after_rollback.append(failed)
    await context.finish(False)
    assert "private-storage-path" not in stream.getvalue()
    assert "storage_cleanup_pending" in stream.getvalue()
