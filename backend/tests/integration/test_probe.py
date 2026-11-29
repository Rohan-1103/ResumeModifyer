import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from app.core import readiness

pytestmark = pytest.mark.integration


def test_real_unavailable_database(client):
    # Real driver and TCP refusal at loopback port 1, not a mocked readiness dependency.
    result = client.get("/api/v1/ready")
    assert result.status_code == 503
    assert "private-db-password" not in result.text
    assert "Connection" not in result.text


def test_probe_query_and_close(settings, monkeypatch):
    connection = Mock(fetchval=AsyncMock(return_value=1), close=AsyncMock())
    connect = AsyncMock(return_value=connection)
    monkeypatch.setattr(readiness.asyncpg, "connect", connect)
    assert asyncio.run(readiness.check_database(settings)) is True
    connection.fetchval.assert_awaited_once_with("SELECT 1")
    connection.close.assert_awaited_once()
    assert connect.call_args.args[0].startswith("postgresql://")


def test_probe_timeout_closes_connection(settings, monkeypatch):
    async def slow_query(_query):
        await asyncio.sleep(1)

    settings.database_connect_timeout_seconds = 0.01
    connection = Mock(fetchval=slow_query, close=AsyncMock())
    monkeypatch.setattr(readiness.asyncpg, "connect", AsyncMock(return_value=connection))
    assert asyncio.run(readiness.check_database(settings)) is False
    connection.close.assert_awaited_once()


def test_probe_failed_cleanup_terminates(settings, monkeypatch):
    connection = Mock(
        fetchval=AsyncMock(return_value=1), close=AsyncMock(side_effect=OSError("secret"))
    )
    monkeypatch.setattr(readiness.asyncpg, "connect", AsyncMock(return_value=connection))
    assert asyncio.run(readiness.check_database(settings)) is True
    connection.terminate.assert_called_once()
