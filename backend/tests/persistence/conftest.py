"""These tests deliberately require a disposable real PostgreSQL database."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.db.database import Database
from app.db.models import Base

BACKEND = Path(__file__).resolve().parents[2]


@pytest.fixture
def migrator():
    return migrate


def migrate(url: str, *args: str) -> str:
    env = {**os.environ, "DATABASE_URL": url, "APP_ENV": "test"}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    # Do not echo raw database errors/connection strings from a failed migration.
    assert result.returncode == 0, "Migration command failed; inspect isolated database locally"
    return result.stdout


@pytest.fixture(scope="session")
def pg_url():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.fail("TEST_DATABASE_URL must point to a disposable PostgreSQL database ending _test")
    parsed = make_url(url)
    assert parsed.drivername in {"postgresql", "postgresql+asyncpg"}
    assert parsed.database and parsed.database.endswith("_test"), "Refusing non-test database"
    assert parsed.query == {}, "Test URL options are not accepted"
    migrate(url, "upgrade", "head")
    return url


@pytest_asyncio.fixture
async def database(pg_url):
    db = Database(Settings(_env_file=None, database_url=pg_url, app_env="test"))
    try:
        async with db.transaction() as session:
            tables = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
            await session.execute(text(f"TRUNCATE {tables} CASCADE"))
        yield db
    finally:
        await db.close()
