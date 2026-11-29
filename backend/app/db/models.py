"""Persistence records; JSON payload validation belongs to the consuming domain services."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class Record:
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Session(Record, Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), server_default="active")
    selected_jd_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "job_descriptions.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_sessions_selected_jd_id_job_descriptions",
        )
    )
    __table_args__ = (
        CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name="token_hash"),
        CheckConstraint("status IN ('active', 'expired', 'deleted')", name="status"),
        CheckConstraint("expires_at > created_at", name="expiry"),
    )


class Resume(Record, Base):
    __tablename__ = "resumes"
    session_id: Mapped[UUID] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"))
    source_format: Mapped[str] = mapped_column(String(8))
    storage_key: Mapped[str] = mapped_column(Text)
    original_cdm: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    working_cdm: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    revision: Mapped[int] = mapped_column(Integer, server_default="1")
    protected_hash: Mapped[str | None] = mapped_column(String(64))
    upload_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    __table_args__ = (
        UniqueConstraint("session_id", "id", name="uq_resumes_owner_id"),
        Index(
            "uq_resumes_active_session",
            "session_id",
            unique=True,
            postgresql_where=text("is_active"),
        ),
        CheckConstraint("source_format IN ('pdf', 'docx')", name="format"),
        CheckConstraint("revision >= 1", name="revision"),
        CheckConstraint("length(storage_key) > 0", name="storage_key"),
        CheckConstraint("protected_hash ~ '^[0-9a-f]{64}$'", name="protected_hash"),
        CheckConstraint("jsonb_typeof(original_cdm) = 'object'", name="original_object"),
        CheckConstraint("jsonb_typeof(working_cdm) = 'object'", name="working_object"),
        CheckConstraint(
            "(original_cdm IS NULL AND working_cdm IS NULL "
            "AND protected_hash IS NULL AND revision = 1) "
            "OR (original_cdm IS NOT NULL AND working_cdm IS NOT NULL "
            "AND protected_hash IS NOT NULL)",
            name="parse_state",
        ),
    )


class JobDescription(Record, Base):
    __tablename__ = "job_descriptions"
    session_id: Mapped[UUID | None] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"))
    source_type: Mapped[str] = mapped_column(String(8))
    raw_description: Mapped[str] = mapped_column(Text)
    structured_requirements: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    __table_args__ = (
        CheckConstraint(
            "(source_type = 'demo' AND session_id IS NULL) OR "
            "(source_type = 'custom' AND session_id IS NOT NULL)",
            name="ownership",
        ),
        CheckConstraint("version >= 1", name="version"),
    )


class Workflow(Record, Base):
    __tablename__ = "workflows"
    session_id: Mapped[UUID] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"))
    resume_id: Mapped[UUID] = mapped_column()
    jd_id: Mapped[UUID] = mapped_column(ForeignKey("job_descriptions.id", ondelete="CASCADE"))
    mode: Mapped[str | None] = mapped_column(String(1))
    state: Mapped[str] = mapped_column(String(32), server_default="created")
    revision: Mapped[int] = mapped_column(Integer, server_default="1")
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "resume_id"],
            ["resumes.session_id", "resumes.id"],
            ondelete="CASCADE",
            name="fk_workflows_owned_resume",
        ),
        Index(
            "uq_workflows_active_session",
            "session_id",
            unique=True,
            postgresql_where=text("is_active"),
        ),
        CheckConstraint("mode IS NULL OR mode IN ('A', 'B')", name="mode"),
        CheckConstraint("revision >= 1", name="revision"),
        CheckConstraint(
            "state IN ('created','input_pending','parsing','reconstruction_review',"
            "'inputs_ready','analyzing','awaiting_skill_selection','skills_confirmed',"
            "'generating_changes','awaiting_approval','editing','ready_for_export',"
            "'exporting','completed','failed','expired')",
            name="state",
        ),
    )


class WorkflowRecord(Record):
    workflow_id: Mapped[UUID] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE"), index=True
    )


class ProposedChange(WorkflowRecord, Base):
    __tablename__ = "proposed_changes"
    target_id: Mapped[str] = mapped_column(Text)
    operation: Mapped[str] = mapped_column(String(32))
    original_value: Mapped[Any] = mapped_column(JSONB, nullable=False)
    proposed_value: Mapped[Any] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(16), server_default="pending")
    revision: Mapped[int] = mapped_column(Integer)
    __table_args__ = (
        CheckConstraint("revision >= 1", name="revision"),
        CheckConstraint(
            "status IN ('pending','approved','rejected','edited','stale')", name="status"
        ),
    )


class SkillConfirmation(WorkflowRecord, Base):
    __tablename__ = "skill_confirmations"
    skill_id: Mapped[str] = mapped_column(Text)
    confirmation_status: Mapped[str] = mapped_column(String(16), server_default="pending")
    evidence_ids: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")
    __table_args__ = (
        UniqueConstraint("workflow_id", "skill_id"),
        CheckConstraint("confirmation_status IN ('pending','confirmed','rejected')", name="status"),
        CheckConstraint("jsonb_typeof(evidence_ids) = 'array'", name="evidence_array"),
    )


class ResumeAnalysis(WorkflowRecord, Base):
    __tablename__ = "resume_analysis"
    initial_score: Mapped[float | None]
    current_score: Mapped[float | None]
    breakdown: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    ats_results: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    __table_args__ = (
        UniqueConstraint("workflow_id"),
        CheckConstraint("initial_score BETWEEN 0 AND 100", name="initial_score"),
        CheckConstraint("current_score BETWEEN 0 AND 100", name="current_score"),
    )


class GenerationJob(WorkflowRecord, Base):
    __tablename__ = "generation_jobs"
    job_type: Mapped[str] = mapped_column(String(64))
    input_revision: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), server_default="queued")
    attempts: Mapped[int] = mapped_column(Integer, server_default="0")
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(64))
    __table_args__ = (
        CheckConstraint("input_revision >= 1 AND attempts >= 0", name="counters"),
        CheckConstraint(
            "status IN ('queued','running','completed','failed','cancelled')", name="status"
        ),
    )


class ExportFile(WorkflowRecord, Base):
    __tablename__ = "export_files"
    document_revision: Mapped[int] = mapped_column(Integer)
    format: Mapped[str] = mapped_column(String(8))
    storage_key: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("document_revision >= 1", name="revision"),
        CheckConstraint("format IN ('pdf','docx')", name="format"),
    )


class AIUsage(Record, Base):
    __tablename__ = "ai_usage"
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), index=True
    )
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(Text)
    token_counts: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    latency: Mapped[float | None]
    status: Mapped[str] = mapped_column(String(16))
    __table_args__ = (CheckConstraint("latency >= 0", name="latency"),)


class PendingFileDeletion(Record, Base):
    __tablename__ = "pending_file_deletions"
    storage_key: Mapped[str] = mapped_column(Text, unique=True)
