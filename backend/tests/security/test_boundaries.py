import json
import logging
from io import StringIO

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import LOGGER, JsonFormatter
from app.main import create_app

pytestmark = pytest.mark.security


def test_U01_T07_unexpected_and_validation_errors(app, client, monkeypatch):
    stream = StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    monkeypatch.setattr(LOGGER, "handlers", [handler])

    @app.get("/test/fail")
    async def fail():
        raise RuntimeError("private-provider-key and personal-resume-text")

    @app.get("/test/number")
    async def number(value: int):
        return value

    response = client.get("/test/fail?secret=private-query")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert client.get("/test/number?value=private-input").json()["error"]["code"] == "INVALID_INPUT"
    output = stream.getvalue()
    for secret in (
        "private-provider-key",
        "personal-resume-text",
        "private-query",
        "private-input",
    ):
        assert secret not in output and secret not in response.text
    lines = [json.loads(line) for line in output.splitlines()]
    assert any(line["event"] == "request_failed" for line in lines)
    assert all("request_id" in line for line in lines)


def test_http_exception_detail_is_not_public(app, client):
    @app.get("/test/private")
    async def fail():
        raise HTTPException(400, "database-password")

    result = client.get("/test/private")
    assert result.status_code == 400 and "database-password" not in result.text


def test_U01_T08_production_settings_not_exposed(settings):
    production = Settings(
        _env_file=None,
        database_url=settings.database_url,
        app_env="production",
        allowed_origins="https://app.example.test",
        groq_api_key="provider-canary",
    )
    with TestClient(create_app(production)) as client:
        for path in ("/api/v1/health", "/api/v1/ready", "/openapi.json", "/docs"):
            response = client.get(path)
            assert "provider-canary" not in response.text
            assert "private-db-password" not in response.text
        assert client.get("/docs").status_code == 404


def test_exact_cors_origins(client):
    allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    denied = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000.attacker.test"})
    assert allowed.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"
    assert "Access-Control-Allow-Origin" not in denied.headers


def test_json_logger_ignores_message_exception_and_extras():
    record = logging.LogRecord(
        "test", logging.ERROR, "private-path", 1, "private-message", (), None
    )
    record.secret = "private-extra"
    result = JsonFormatter().format(record)
    assert set(json.loads(result)) == {"timestamp", "level", "event"}
    assert "private" not in result
