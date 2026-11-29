import pytest
from pydantic import ValidationError

from app.core.config import Settings

pytestmark = pytest.mark.unit


def test_U01_T01_valid_configuration(settings):
    assert settings.max_resume_pages == 10
    assert settings.cors_origins == ["http://localhost:3000"]
    assert settings.ai_free_only is True and settings.ai_fallback_enabled is False
    assert "private-db-password" not in repr(settings)


def test_U01_T02_missing_required_configuration(settings, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError, match="database_url") as caught:
        Settings(_env_file=None)
    assert "private-db-password" not in str(caught.value)


@pytest.mark.parametrize("value", ["not-a-number", 0, -1, 101])
def test_U01_T03_invalid_numeric_setting(settings, value):
    with pytest.raises(ValidationError, match="max_resume_pages"):
        Settings(_env_file=None, database_url=settings.database_url, max_resume_pages=value)


@pytest.mark.parametrize("value", ["sqlite:///local.db", "postgresql://", "postgresql://host/"])
def test_invalid_database_url_is_private(settings, value):
    with pytest.raises(ValidationError) as caught:
        Settings(_env_file=None, database_url=value)
    assert value not in str(caught.value)


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "https://user:secret@example.test",
        "http://localhost:bad",
        "",
        "https://example.test/path",
        "https://example.test?q=secret",
    ],
)
def test_reject_unsafe_origins(settings, origin):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=settings.database_url, allowed_origins=origin)


def test_production_requires_https_origins(settings):
    with pytest.raises(ValidationError, match="HTTPS"):
        Settings(_env_file=None, database_url=settings.database_url, app_env="production")
    production = Settings(
        _env_file=None,
        database_url=settings.database_url,
        app_env="production",
        allowed_origins="https://app.example.test/, https://app.example.test",
    )
    assert production.cors_origins == ["https://app.example.test"]


@pytest.mark.parametrize("field,value", [("ai_free_only", False), ("ai_fallback_enabled", True)])
def test_no_paid_or_unapproved_fallback(settings, field, value):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=settings.database_url, **{field: value})
