import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from io import StringIO
from uuid import UUID, uuid4

import httpx
import pytest
import pytest_asyncio
from fastapi import HTTPException, Request
from sqlalchemy import func, select, update

from app.core.config import Settings
from app.core.logging import LOGGER, JsonFormatter
from app.core.responses import response
from app.db.models import JobDescription, ProposedChange, Resume, Session, Workflow
from app.db.repositories import Repositories, ResourceNotFound
from app.main import create_app
from app.sessions.context import session_context
from app.sessions.service import hash_token

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]
WRITE = {"X-Resume-Client": "web", "Origin": "http://localhost:3000"}


@pytest.fixture
def session_app(database, pg_url):
    return create_app(
        Settings(_env_file=None, database_url=pg_url, app_env="test"), database=database
    )


@pytest_asyncio.fixture
async def api_client(session_app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=session_app), base_url="http://test"
    ) as client:
        yield client


async def create(client):
    result = await client.post("/api/v1/sessions", headers=WRITE)
    assert result.status_code == 201
    return UUID(result.json()["data"]["session"]["id"])


async def seed_workspace(database, owner):
    async with database.transaction() as tx:
        repos = Repositories(tx)
        resume = await repos.resumes.add(
            owner,
            Resume(
                session_id=owner,
                source_format="docx",
                storage_key="synthetic/u03",
                original_cdm={"private": "synthetic-original"},
                working_cdm={"private": "synthetic-working"},
                protected_hash="a" * 64,
            ),
        )
        jd = JobDescription(source_type="demo", raw_description="Synthetic shared JD")
        tx.add(jd)
        tx.add(JobDescription(source_type="custom", session_id=owner, raw_description="Custom"))
        await tx.flush()
        workflow = await repos.workflows.add(
            owner,
            Workflow(
                session_id=owner, resume_id=resume.id, jd_id=jd.id, mode="A", state="inputs_ready"
            ),
        )
        await repos.proposals.add(
            owner,
            ProposedChange(
                workflow_id=workflow.id,
                target_id="skills",
                operation="add_skill",
                original_value=[],
                proposed_value=["SQL"],
                revision=1,
            ),
        )
        return resume.id, jd.id, workflow.id


async def test_U03_T01_T02_T06_create_restore_hash_only_and_logging(
    api_client, database, monkeypatch
):
    stream = StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    monkeypatch.setattr(LOGGER, "handlers", [handler])
    owner = await create(api_client)
    token = api_client.cookies.get("resume_session")
    async with database.transaction() as tx:
        row = await tx.get(Session, owner)
        assert row.token_hash == hash_token(token) and row.token_hash != token
        assert token not in repr(row.__dict__)
        old_activity = row.last_activity_at
    restored = await api_client.get("/api/v1/sessions/me")
    assert restored.status_code == 200 and restored.json()["data"]["created"] is False
    assert restored.json()["data"]["session"]["id"] == str(owner)
    again = await api_client.post("/api/v1/sessions", headers=WRITE)
    assert again.status_code == 200 and api_client.cookies.get("resume_session") == token
    assert token not in restored.text and hash_token(token) not in restored.text
    assert token not in stream.getvalue() and hash_token(token) not in stream.getvalue()
    assert restored.headers["Cache-Control"] == "no-store"
    assert restored.headers["X-Request-ID"] == restored.json()["meta"]["request_id"]
    async with database.transaction() as tx:
        assert await tx.scalar(select(func.count()).select_from(Session)) == 1
        assert (await tx.get(Session, owner)).last_activity_at >= old_activity


@pytest.mark.parametrize("cookie", [None, "short", "z" * 43, "' OR 1=1 --", "a" * 5000])
async def test_U03_T03_invalid_credentials_cannot_access_or_create(api_client, database, cookie):
    headers = WRITE.copy()
    if cookie is not None:
        headers["Cookie"] = "resume_session=" + cookie
    result = await api_client.get("/api/v1/sessions/me", headers=headers)
    assert result.status_code == 401 and result.json()["error"]["code"] == "INVALID_SESSION"
    assert "Max-Age=0" in result.headers["set-cookie"]
    if cookie is not None:
        result = await api_client.post("/api/v1/sessions", headers=headers)
        assert result.status_code == 401
    async with database.transaction() as tx:
        assert await tx.scalar(select(func.count()).select_from(Session)) == 0


async def test_duplicate_cookies_rejected(api_client):
    await create(api_client)
    token = api_client.cookies.get("resume_session")
    result = await api_client.get(
        "/api/v1/sessions/me", headers={"Cookie": f"resume_session={token}; resume_session={token}"}
    )
    assert result.status_code == 401


@pytest.mark.parametrize("expiry", ["idle", "absolute", "status"])
async def test_U03_T04_expired_server_state_ignores_retained_cookie(api_client, database, expiry):
    owner = await create(api_client)
    token = api_client.cookies.get("resume_session")
    now = datetime.now(UTC)
    changes = {
        "idle": {
            "last_activity_at": now - timedelta(hours=25),
            "expires_at": now + timedelta(hours=1),
        },
        "absolute": {
            "created_at": now - timedelta(hours=73),
            "expires_at": now + timedelta(hours=1),
        },
        "status": {"status": "expired"},
    }
    async with database.transaction() as tx:
        await tx.execute(update(Session).where(Session.id == owner).values(**changes[expiry]))
    for method, path in [("GET", "/api/v1/sessions/me"), ("POST", "/api/v1/sessions")]:
        result = await api_client.request(
            method, path, headers={**WRITE, "Cookie": f"resume_session={token}"}
        )
        assert result.status_code == 410 and result.json()["error"]["code"] == "SESSION_EXPIRED"
        assert "Max-Age=0" in result.headers["set-cookie"]


async def test_U03_T05_activity_caps_at_absolute_limit(api_client, database):
    owner = await create(api_client)
    created = datetime.now(UTC) - timedelta(hours=71)
    async with database.transaction() as tx:
        await tx.execute(
            update(Session)
            .where(Session.id == owner)
            .values(created_at=created, last_activity_at=datetime.now(UTC) - timedelta(hours=1))
        )
    result = await api_client.get("/api/v1/sessions/me")
    assert result.status_code == 200
    data = result.json()["data"]["session"]
    assert datetime.fromisoformat(data["expires_at"]) == created + timedelta(hours=72)
    assert data["expires_at"] == data["absolute_expires_at"]


async def test_U03_T07_production_cookie_create_refresh_and_delete(database, pg_url):
    settings = Settings(
        _env_file=None,
        database_url=pg_url,
        app_env="production",
        allowed_origins="https://app.example.test",
        session_cookie_name="__Host-resume",
    )
    app = create_app(settings, database=database)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="https://api.example.test"
    ) as client:
        for method, path in [
            ("POST", "/api/v1/sessions"),
            ("GET", "/api/v1/sessions/me"),
            ("DELETE", "/api/v1/sessions/me"),
        ]:
            result = await client.request(method, path, headers={"X-Resume-Client": "web"})
            assert result.status_code in {200, 201}
            cookie = result.headers["set-cookie"]
            assert all(
                value in cookie
                for value in ["__Host-resume=", "HttpOnly", "Secure", "SameSite=lax", "Path=/"]
            )
            assert "Domain=" not in cookie
            if method == "DELETE":
                assert "Max-Age=0" in cookie


async def test_U03_T08_workspace_scope_ignores_client_identity(session_app, api_client, database):
    owner = await create(api_client)
    resume, jd, flow = await seed_workspace(database, owner)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=session_app), base_url="http://test"
    ) as other:
        stranger = await create(other)
        result = await other.get(
            f"/api/v1/sessions/me?session_id={owner}", headers={"X-Session-ID": str(owner)}
        )
        assert result.json()["data"]["session"]["id"] == str(stranger)
        assert result.json()["data"]["workspace"]["resume_id"] is None

        @session_app.get("/api/v1/test/private/{target}")
        async def private(request: Request, target: UUID):
            context = session_context(request)
            context.require_owned(target)
            return response(request, data={"owned": True})

        assert (await other.get(f"/api/v1/test/private/{owner}")).status_code == 403
        assert (await api_client.get(f"/api/v1/test/private/{owner}")).status_code == 200
        async with database.transaction() as tx:
            with pytest.raises(ResourceNotFound):
                await Repositories(tx).resumes.get(stranger, resume)
    result = await api_client.get("/api/v1/sessions/me")
    assert result.json()["data"]["workspace"] == {
        "resume_id": str(resume),
        "document_revision": 1,
        "workflow_id": str(flow),
        "jd_id": str(jd),
        "mode": "A",
        "state": "inputs_ready",
    }
    assert "synthetic-original" not in result.text and "synthetic-working" not in result.text


async def test_U03_T09_reset_invalidates_and_cascades(api_client, database):
    owner = await create(api_client)
    _, jd, _ = await seed_workspace(database, owner)
    token = api_client.cookies.get("resume_session")
    result = await api_client.delete("/api/v1/sessions/me", headers=WRITE)
    assert result.status_code == 200 and result.json()["data"] == {"reset": True}
    assert "Max-Age=0" in result.headers["set-cookie"]
    assert (
        await api_client.get("/api/v1/sessions/me", headers={"Cookie": f"resume_session={token}"})
    ).status_code == 401
    async with database.transaction() as tx:
        assert await tx.get(Session, owner) is None
        for model in [Resume, Workflow, ProposedChange]:
            assert await tx.scalar(select(func.count()).select_from(model)) == 0
        assert (await tx.get(JobDescription, jd)).source_type == "demo"
        assert await tx.scalar(select(func.count()).select_from(JobDescription)) == 1
    assert await create(api_client) != owner


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-Resume-Client": "wrong"},
        {"X-Resume-Client": "web", "Origin": "http://localhost:3000.attacker.test"},
        {"X-Resume-Client": "web", "Origin": "null"},
        {"X-Resume-Client": "web", "Sec-Fetch-Site": "cross-site"},
    ],
)
async def test_CSRF_rejected_before_database_write(api_client, database, headers):
    result = await api_client.post("/api/v1/sessions", headers=headers)
    assert result.status_code == 403 and "set-cookie" not in result.headers
    async with database.transaction() as tx:
        assert await tx.scalar(select(func.count()).select_from(Session)) == 0


async def test_credentialed_CORS_preflight_and_simple_request(api_client):
    result = await api_client.options(
        "/api/v1/sessions",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-Resume-Client",
        },
    )
    assert result.status_code == 200
    assert result.headers["Access-Control-Allow-Credentials"] == "true"
    assert result.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"
    denied = await api_client.options(
        "/api/v1/sessions",
        headers={"Origin": "https://attacker.test", "Access-Control-Request-Method": "POST"},
    )
    assert denied.status_code == 400 and "Access-Control-Allow-Origin" not in denied.headers
    assert (
        await api_client.post("/api/v1/sessions", headers={"Origin": "http://localhost:3000"})
    ).status_code == 403


@pytest.mark.parametrize(
    "headers",
    [
        [("X-Resume-Client", "web"), ("X-Resume-Client", "web")],
        [
            ("X-Resume-Client", "web"),
            ("Origin", "http://localhost:3000"),
            ("Origin", "http://localhost:3000"),
        ],
    ],
)
async def test_ambiguous_security_headers_rejected(api_client, headers):
    assert (await api_client.post("/api/v1/sessions", headers=headers)).status_code == 403


async def test_private_routes_fail_closed_and_invalid_origin_does_not_log_out(api_client):
    assert (await api_client.get("/api/v1/future-private-resource")).status_code == 401
    assert (await api_client.get("/api/v1/sessions")).status_code == 405
    owner = await create(api_client)
    token = api_client.cookies.get("resume_session")
    result = await api_client.get(
        "/api/v1/sessions/me", headers={"Origin": "https://attacker.test"}
    )
    assert result.status_code == 403 and "set-cookie" not in result.headers
    result = await api_client.post(
        "/api/v1/sessions", headers=WRITE, json={"session_id": str(uuid4())}
    )
    assert result.status_code == 200 and result.json()["data"]["session"]["id"] == str(owner)
    assert api_client.cookies.get("resume_session") == token


async def test_handler_failure_rolls_back_activity_and_writes(session_app, api_client, database):
    owner = await create(api_client)
    async with database.transaction() as tx:
        old = (await tx.get(Session, owner)).last_activity_at

    @session_app.post("/api/v1/test/fail")
    async def fail(request: Request):
        context = session_context(request)
        await Repositories(context.transaction).jds.add(
            owner,
            JobDescription(
                session_id=owner, source_type="custom", raw_description="must roll back"
            ),
        )
        raise HTTPException(400, "private-detail")

    result = await api_client.post("/api/v1/test/fail", headers=WRITE)
    assert result.status_code == 400 and "set-cookie" not in result.headers
    async with database.transaction() as tx:
        assert (await tx.get(Session, owner)).last_activity_at == old
        assert await tx.scalar(select(func.count()).select_from(JobDescription)) == 0


async def test_commit_failure_emits_no_token_or_committed_session(
    session_app, api_client, database, monkeypatch
):
    original = database.transaction

    @asynccontextmanager
    async def failed_commit():
        async with original() as tx:
            yield tx
            raise RuntimeError("private-connection-password")

    monkeypatch.setattr(database, "transaction", failed_commit)
    result = await api_client.post("/api/v1/sessions", headers=WRITE)
    assert result.status_code == 500 and "set-cookie" not in result.headers
    assert "private-connection-password" not in result.text
    async with original() as tx:
        assert await tx.scalar(select(func.count()).select_from(Session)) == 0


async def test_concurrent_restore_reset_serializes_without_resurrection(
    session_app, api_client, database
):
    owner = await create(api_client)
    token = api_client.cookies.get("resume_session")
    entered, release = asyncio.Event(), asyncio.Event()

    @session_app.get("/api/v1/test/hold")
    async def hold(request: Request):
        assert session_context(request).record.id == owner
        entered.set()
        await asyncio.wait_for(release.wait(), 5)
        return response(request, data={"ok": True})

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=session_app), base_url="http://test"
    ) as other:
        headers = {**WRITE, "Cookie": f"resume_session={token}"}
        restore = asyncio.create_task(api_client.get("/api/v1/test/hold"))
        await asyncio.wait_for(entered.wait(), 5)
        reset = asyncio.create_task(other.delete("/api/v1/sessions/me", headers=headers))
        try:
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(asyncio.shield(reset), 0.15)
        finally:
            release.set()
        assert (await restore).status_code == 200
        assert (await asyncio.wait_for(reset, 5)).status_code == 200
        assert (await other.get("/api/v1/sessions/me", headers=headers)).status_code == 401
    async with database.transaction() as tx:
        assert await tx.get(Session, owner) is None
