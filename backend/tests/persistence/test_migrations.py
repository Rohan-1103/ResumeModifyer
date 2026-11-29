import pytest
from sqlalchemy import inspect, text

from app.core.config import Settings
from app.db.database import Database
from app.db.models import Base

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_migration_upgrade_downgrade_reapply_and_drift(pg_url, migrator, database):
    migrate = migrator
    migrate(pg_url, "downgrade", "base")
    db = Database(Settings(_env_file=None, database_url=pg_url, app_env="test"))
    try:
        async with db.engine.connect() as conn:
            tables = await conn.run_sync(lambda sync: inspect(sync).get_table_names())
            assert set(tables) <= {"alembic_version"}
            assert (
                await conn.scalar(
                    text("SELECT count(*) FROM pg_proc WHERE proname LIKE 'u02_guard_%'")
                )
                == 0
            )
    finally:
        await db.close()
    migrate(pg_url, "upgrade", "head")
    assert "No new upgrade operations detected" in migrate(pg_url, "check")
    sql = migrate(pg_url, "upgrade", "head", "--sql")
    assert "CREATE TABLE resumes" in sql and "CREATE TRIGGER guard_resume" in sql
    db = Database(Settings(_env_file=None, database_url=pg_url, app_env="test"))
    try:
        async with db.engine.connect() as conn:
            tables = await conn.run_sync(lambda sync: inspect(sync).get_table_names())
            assert set(tables) == set(Base.metadata.tables) | {"alembic_version"}
            assert await conn.scalar(text("SELECT version_num FROM alembic_version")) == "0002"
    finally:
        await db.close()
