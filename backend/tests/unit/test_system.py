from uuid import UUID

import pytest

from app.core.readiness import database_ready

pytestmark = pytest.mark.unit


def test_U01_T04_health_is_liveness(client, app):
    async def forbidden_probe():
        raise AssertionError("Health must not query the database")

    app.dependency_overrides[database_ready] = forbidden_probe
    result = client.get("/api/v1/health", headers={"X-Request-ID": "untrusted-incoming-id"})
    assert result.status_code == 200
    body = result.json()
    assert body["data"] == {"status": "ok", "service": "ResumeModifier"}
    assert body["success"] is True and body["error"] is None
    assert str(UUID(body["meta"]["request_id"])) == result.headers["X-Request-ID"]
    assert body["meta"]["document_revision"] is None
    assert result.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("available,status", [(True, 200), (False, 503)])
def test_U01_T05_readiness(client, app, available, status):
    async def probe():
        return available

    app.dependency_overrides[database_ready] = probe
    result = client.get("/api/v1/ready")
    assert result.status_code == status
    if available:
        assert result.json()["data"]["checks"] == {"database": "ok"}
    else:
        assert result.json()["error"]["details"] == {"database": "unavailable"}
        assert result.json()["error"]["code"] == "SERVICE_UNAVAILABLE"


@pytest.mark.parametrize(
    "method,path,status,code",
    [
        ("get", "/missing?secret=do-not-log", 404, "RESOURCE_NOT_FOUND"),
        ("post", "/api/v1/health", 405, "METHOD_NOT_ALLOWED"),
    ],
)
def test_U01_T07_http_errors(client, method, path, status, code):
    result = client.request(method, path)
    assert result.status_code == status
    assert result.json()["error"]["code"] == code
    assert result.json()["success"] is False and result.json()["data"] is None
