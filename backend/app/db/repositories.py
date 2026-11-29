"""Internal repositories. They flush; only the caller's unit of work commits."""

from typing import Any, Protocol, cast
from uuid import UUID

from sqlalchemy import Select, delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AIUsage,
    ExportFile,
    GenerationJob,
    JobDescription,
    ProposedChange,
    Resume,
    ResumeAnalysis,
    Session,
    SkillConfirmation,
    Workflow,
    WorkflowRecord,
)


class ResourceNotFound(Exception):
    """Resource unavailable within the caller's ownership scope."""


class RevisionConflict(Exception):
    """Expected revision does not match an accessible working document."""


class ResumeStore(Protocol):
    async def get(self, session_id: UUID, record_id: UUID) -> Resume: ...

    async def replace_working(
        self, session_id: UUID, record_id: UUID, expected_revision: int, document: dict[str, Any]
    ) -> int: ...


class SessionStore(Protocol):
    async def add(self, record: Session) -> Session: ...

    async def get(self, session_id: UUID) -> Session: ...

    async def delete(self, session_id: UUID) -> None: ...

    async def find_locked(self, token_hash: str) -> Session | None: ...

    async def flush(self) -> None: ...


class OwnedStore[T](Protocol):
    async def get(self, session_id: UUID, record_id: UUID) -> T: ...

    async def add(self, session_id: UUID, record: T) -> T: ...


class SessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, record: Session) -> Session:
        self.session.add(record)
        await self.session.flush()
        return record

    async def get(self, session_id: UUID) -> Session:
        record = await self.session.get(Session, session_id)
        if record is None:
            raise ResourceNotFound
        return record

    async def find_locked(self, token_hash: str) -> Session | None:
        result = await self.session.execute(
            select(Session).where(Session.token_hash == token_hash).with_for_update()
        )
        return result.scalar_one_or_none()

    async def flush(self) -> None:
        await self.session.flush()

    async def delete(self, session_id: UUID) -> None:
        result = await self.session.execute(
            delete(Session).where(Session.id == session_id).returning(Session.id)
        )
        if result.scalar_one_or_none() is None:
            raise ResourceNotFound


class OwnedRepository[
    T: Resume
    | JobDescription
    | Workflow
    | ProposedChange
    | SkillConfirmation
    | ResumeAnalysis
    | GenerationJob
    | ExportFile
    | AIUsage
]:
    def __init__(self, session: AsyncSession, model: type[T]) -> None:
        if not issubclass(model, (Resume, JobDescription, Workflow, WorkflowRecord, AIUsage)):
            raise TypeError("Only owned records are supported")
        self.session = session
        self.model = model

    def _query(self, session_id: UUID) -> Select[tuple[T]]:
        statement = select(self.model)
        model = self.model
        if issubclass(model, WorkflowRecord):
            return statement.join(Workflow, model.workflow_id == Workflow.id).where(
                Workflow.session_id == session_id
            )
        owned = cast(type[Resume | JobDescription | Workflow | AIUsage], model)
        return statement.where(owned.session_id == session_id)

    async def get(self, session_id: UUID, record_id: UUID) -> T:
        record = (
            await self.session.execute(self._query(session_id).where(self.model.id == record_id))
        ).scalar_one_or_none()
        if record is None:
            raise ResourceNotFound
        return record

    async def add(self, session_id: UUID, record: T) -> T:
        if type(record) is not self.model:
            raise TypeError("Repository model mismatch")
        if isinstance(record, WorkflowRecord):
            await OwnedRepository(self.session, Workflow).get(session_id, record.workflow_id)
        elif record.session_id != session_id:
            raise ResourceNotFound
        self.session.add(record)
        await self.session.flush()
        return record


class ResumeRepository(OwnedRepository[Resume]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Resume)

    async def replace_working(
        self, session_id: UUID, record_id: UUID, expected_revision: int, document: dict[str, Any]
    ) -> int:
        if expected_revision < 1:
            raise ValueError("Expected revision must be positive")
        result = await self.session.execute(
            update(Resume)
            .where(
                Resume.id == record_id,
                Resume.session_id == session_id,
                Resume.revision == expected_revision,
                Resume.original_cdm.is_not(None),
                Resume.is_active.is_(True),
            )
            .values(working_cdm=document, revision=Resume.revision + 1)
            .returning(Resume.revision)
        )
        revision = result.scalar_one_or_none()
        if revision is None:
            raise RevisionConflict
        return revision


class JobDescriptionRepository(OwnedRepository[JobDescription]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, JobDescription)

    async def get_available(self, session_id: UUID, record_id: UUID) -> JobDescription:
        result = await self.session.scalar(
            select(JobDescription).where(
                JobDescription.id == record_id,
                (JobDescription.session_id == session_id) | (JobDescription.source_type == "demo"),
            )
        )
        if result is None:
            raise ResourceNotFound
        return result


class Repositories:
    def __init__(self, session: AsyncSession) -> None:
        self.sessions = SessionRepository(session)
        self.resumes = ResumeRepository(session)
        self.jds = JobDescriptionRepository(session)
        self.workflows = OwnedRepository(session, Workflow)
        self.proposals = OwnedRepository(session, ProposedChange)
        self.confirmations = OwnedRepository(session, SkillConfirmation)
        self.analyses = OwnedRepository(session, ResumeAnalysis)
        self.jobs = OwnedRepository(session, GenerationJob)
        self.exports = OwnedRepository(session, ExportFile)
        self.ai_usage = OwnedRepository(session, AIUsage)
