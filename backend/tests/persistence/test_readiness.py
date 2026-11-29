import httpx
import pytest

from app.core.config import Settings
from app.main import create_app

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_U01_ready_against_real_healthy_postgres(pg_url):
    app = create_app(Settings(_env_file=None, database_url=pg_url, app_env="test"))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/v1/ready")
        assert response.status_code == 200
        assert response.json()["data"]["checks"] == {"database": "ok"}
