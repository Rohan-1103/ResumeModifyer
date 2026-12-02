"""Private configuration; never serialize this model into a public response."""

from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, PostgresDsn, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_name: Literal["ResumeModifier"] = "ResumeModifier"
    api_version: Literal["v1"] = "v1"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: SecretStr
    database_connect_timeout_seconds: float = Field(default=2, gt=0, le=10)
    allowed_origins: str = "http://localhost:3000"
    max_resume_file_size_mb: int = Field(default=10, gt=0, le=100)
    max_resume_pages: int = Field(default=10, gt=0, le=100)
    max_jd_characters: int = Field(default=30_000, gt=0, le=100_000)
    temp_storage_path: Path = Path("storage/temp")
    max_docx_expanded_size_mb: int = Field(default=50, gt=0, le=200)
    max_docx_entries: int = Field(default=1000, gt=0, le=5000)
    max_docx_compression_ratio: int = Field(default=100, gt=0, le=1000)
    document_inspection_timeout_seconds: float = Field(default=10, gt=0, le=30)
    resume_upload_timeout_seconds: float = Field(default=30, gt=0, le=120)
    ocr_enabled: bool = True
    ocr_language: Literal["eng"] = "eng"
    ocr_tessdata_path: Path = Path("resources/tessdata")
    ocr_dpi: int = Field(default=200, ge=72, le=300)
    ocr_max_pixels: int = Field(default=8_000_000, ge=10_000, le=16_000_000)
    ocr_max_dimension: int = Field(default=4096, ge=128, le=8192)
    ocr_page_timeout_seconds: float = Field(default=15, gt=0, le=60)
    ocr_min_mean_confidence: float = Field(default=0.85, ge=0, le=1)
    ocr_min_word_confidence: float = Field(default=0.6, ge=0, le=1)
    session_inactivity_ttl_hours: int = Field(default=24, gt=0, le=720)
    session_absolute_ttl_hours: int = Field(default=72, gt=0, le=8760)
    session_cookie_name: str = Field(default="resume_session", pattern=r"^[A-Za-z0-9_-]{1,64}$")
    session_cookie_secure: bool = False
    ai_free_only: Literal[True] = True
    ai_fallback_enabled: Literal[False] = False
    ai_provider: Literal["groq", "openrouter", "huggingface"] = "groq"
    ai_model: str = ""
    groq_api_key: SecretStr = SecretStr("")
    openrouter_api_key: SecretStr = SecretStr("")
    huggingface_api_key: SecretStr = SecretStr("")

    @field_validator("ai_free_only", "ai_fallback_enabled", mode="before")
    @classmethod
    def parse_policy_flags(cls, value: object) -> object:
        if isinstance(value, str) and value.lower() in {"true", "false"}:
            return value.lower() == "true"
        return value

    @field_validator("database_url")
    @classmethod
    def valid_database_url(cls, value: SecretStr) -> SecretStr:
        try:
            parsed = PostgresDsn(value.get_secret_value())
            if parsed.scheme not in {"postgresql", "postgresql+asyncpg"}:
                raise ValueError
            if not parsed.path or parsed.path == "/":
                raise ValueError
        except ValueError:
            raise ValueError("DATABASE_URL must identify a PostgreSQL database") from None
        return value

    @field_validator("allowed_origins")
    @classmethod
    def valid_origins(cls, value: str) -> str:
        origins = []
        for candidate in value.split(","):
            candidate = candidate.strip().rstrip("/")
            try:
                parsed = urlsplit(candidate)
                valid = (
                    parsed.scheme in {"http", "https"}
                    and parsed.hostname
                    and "*" not in candidate
                    and not parsed.username
                    and not parsed.password
                    and not parsed.query
                    and not parsed.fragment
                    and not parsed.path
                    and (parsed.port is None or parsed.port > 0)
                )
            except ValueError:
                valid = False
            if not valid:
                raise ValueError("ALLOWED_ORIGINS must contain explicit HTTP(S) origins")
            origins.append(candidate)
        return ",".join(dict.fromkeys(origins))

    @model_validator(mode="after")
    def production_origins(self) -> Self:
        if self.app_env == "production" and any(
            not origin.startswith("https://") for origin in self.cors_origins
        ):
            raise ValueError("Production ALLOWED_ORIGINS must use HTTPS")
        return self

    @property
    def cors_origins(self) -> list[str]:
        return self.allowed_origins.split(",")

    @model_validator(mode="after")
    def session_policy(self) -> Self:
        if self.session_inactivity_ttl_hours > self.session_absolute_ttl_hours:
            raise ValueError("Session inactivity TTL must not exceed absolute TTL")
        if self.session_cookie_name.startswith(("__Host-", "__Secure-")) and not self.secure_cookie:
            raise ValueError("Secure cookie prefixes require secure cookies")
        return self

    @property
    def secure_cookie(self) -> bool:
        return self.app_env == "production" or self.session_cookie_secure
