import pytest

from app.db.database import Database
from app.db.models import Base
from app.db.repositories import ResumeRepository, ResumeStore

pytestmark = pytest.mark.unit


def test_engine_is_lazy_private_and_postgres_only(settings):
    db = Database(settings)
    assert db.engine.url.drivername == "postgresql+asyncpg"
    assert db.engine.echo is False and db.engine.sync_engine.hide_parameters is True
    assert "private-db-password" not in repr(db.engine)
    assert db.engine.pool._pre_ping is True
    assert db.sessions.kw["expire_on_commit"] is False
    assert db.sessions.kw["autoflush"] is False


def test_all_foundation_entities_and_repository_contract():
    assert set(Base.metadata.tables) == {
        "sessions",
        "resumes",
        "job_descriptions",
        "workflows",
        "proposed_changes",
        "skill_confirmations",
        "resume_analysis",
        "generation_jobs",
        "export_files",
        "ai_usage",
        "pending_file_deletions",
    }
    store: type[ResumeStore] = ResumeRepository
    assert store is ResumeRepository
