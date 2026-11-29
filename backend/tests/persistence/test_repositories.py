import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.db.models import (
    AIUsage,
    Base,
    ExportFile,
    GenerationJob,
    JobDescription,
    ProposedChange,
    Resume,
    ResumeAnalysis,
    Session,
    SkillConfirmation,
    Workflow,
)
from app.db.repositories import (
    OwnedRepository,
    Repositories,
    ResourceNotFound,
    RevisionConflict,
)

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def session_record():
    return Session(token_hash=uuid4().hex * 2, expires_at=datetime.now(UTC) + timedelta(hours=24))


def resume_record(owner, **overrides):
    return Resume(
        **{
            "session_id": owner,
            "source_format": "docx",
            "storage_key": f"synthetic/{uuid4()}",
            "original_cdm": {"experience": "Synthetic original"},
            "working_cdm": {"experience": "Synthetic original"},
            "protected_hash": "a" * 64,
            **overrides,
        }
    )


async def graph(database, demo=False):
    async with database.transaction() as tx:
        repos = Repositories(tx)
        owner = await repos.sessions.add(session_record())
        other = await repos.sessions.add(session_record())
        resume = await repos.resumes.add(owner.id, resume_record(owner.id))
        jd = JobDescription(
            session_id=None if demo else owner.id,
            source_type="demo" if demo else "custom",
            raw_description="Synthetic JD",
        )
        # Shared demo publishing is a trusted seed operation, not an owned write.
        tx.add(jd)
        await tx.flush()
        flow = await repos.workflows.add(
            owner.id, Workflow(session_id=owner.id, resume_id=resume.id, jd_id=jd.id)
        )
        return owner.id, other.id, resume.id, jd.id, flow.id


async def test_U02_T01_session_roundtrip(database):
    record = session_record()
    async with database.transaction() as tx:
        result = await Repositories(tx).sessions.add(record)
        assert result.id and result.created_at.tzinfo is not None
        assert result.last_activity_at.tzinfo is not None and result.status == "active"
    async with database.transaction() as tx:
        stored = await Repositories(tx).sessions.get(record.id)
        assert stored.token_hash == record.token_hash and stored.expires_at == record.expires_at


async def test_U02_T02_owned_resume_and_JD_reads(database):
    owner, other, resume, jd, _ = await graph(database)
    async with database.transaction() as tx:
        repos = Repositories(tx)
        assert (await repos.resumes.get(owner, resume)).session_id == owner
        assert (await repos.jds.get_available(owner, jd)).session_id == owner
        with pytest.raises(ResourceNotFound):
            await repos.resumes.get(other, resume)
        with pytest.raises(ResourceNotFound):
            await repos.jds.get_available(other, jd)
        with pytest.raises(ResourceNotFound):
            await repos.resumes.add(other, resume_record(owner))


async def test_U02_T03_missing_foreign_key(database):
    with pytest.raises(IntegrityError):
        async with database.transaction() as tx:
            tx.add(resume_record(uuid4()))
            await tx.flush()


@pytest.mark.parametrize("wrong_link", ["resume", "jd"])
async def test_U02_T03_cross_session_workflow_rejected(database, wrong_link):
    owner, other, resume, jd, _ = await graph(database)
    async with database.transaction() as tx:
        repos = Repositories(tx)
        other_resume = await repos.resumes.add(other, resume_record(other))
        other_jd = await repos.jds.add(
            other,
            JobDescription(
                session_id=other, source_type="custom", raw_description="Other synthetic JD"
            ),
        )
        other_resume_id, other_jd_id = other_resume.id, other_jd.id
    with pytest.raises(IntegrityError):
        async with database.transaction() as tx:
            tx.add(
                Workflow(
                    session_id=other,
                    resume_id=resume if wrong_link == "resume" else other_resume_id,
                    jd_id=jd if wrong_link == "jd" else other_jd_id,
                )
            )
            await tx.flush()


async def test_U02_T04_active_resume_unique(database):
    owner, *_ = await graph(database)
    with pytest.raises(IntegrityError):
        async with database.transaction() as tx:
            await Repositories(tx).resumes.add(owner, resume_record(owner))
    async with database.transaction() as tx:
        await Repositories(tx).resumes.add(owner, resume_record(owner, is_active=False))


async def test_U02_T05_active_workflow_unique(database):
    owner, _, resume, jd, _ = await graph(database)
    with pytest.raises(IntegrityError):
        async with database.transaction() as tx:
            await Repositories(tx).workflows.add(
                owner, Workflow(session_id=owner, resume_id=resume, jd_id=jd)
            )
    async with database.transaction() as tx:
        await Repositories(tx).workflows.add(
            owner, Workflow(session_id=owner, resume_id=resume, jd_id=jd, is_active=False)
        )


async def test_U02_T06_revision_and_stale_updates(database):
    owner, other, resume, *_ = await graph(database)
    async with database.transaction() as tx:
        repos = Repositories(tx)
        assert await repos.resumes.replace_working(owner, resume, 1, {"skills": ["SQL"]}) == 2
    for actor, revision in [(owner, 1), (other, 2), (owner, 99)]:
        with pytest.raises(RevisionConflict):
            async with database.transaction() as tx:
                await Repositories(tx).resumes.replace_working(actor, resume, revision, {})
    with pytest.raises(ValueError):
        async with database.transaction() as tx:
            await Repositories(tx).resumes.replace_working(owner, resume, 0, {})
    async with database.transaction() as tx:
        stored = await Repositories(tx).resumes.get(owner, resume)
        assert stored.revision == 2 and stored.working_cdm == {"skills": ["SQL"]}
        assert stored.original_cdm == {"experience": "Synthetic original"}


async def test_U02_T06_concurrent_compare_and_swap(database):
    owner, _, resume, *_ = await graph(database)
    barrier = asyncio.Event()
    started = 0

    async def change(value):
        nonlocal started
        async with database.transaction() as tx:
            # Both writers observe revision 1 in independent transactions.
            assert (await Repositories(tx).resumes.get(owner, resume)).revision == 1
            started += 1
            if started == 2:
                barrier.set()
            await asyncio.wait_for(barrier.wait(), 10)
            return await Repositories(tx).resumes.replace_working(owner, resume, 1, {"v": value})

    results = await asyncio.gather(change("a"), change("b"), return_exceptions=True)
    assert sum(isinstance(item, RevisionConflict) for item in results) == 1
    assert results.count(2) == 1
    async with database.transaction() as tx:
        assert (await Repositories(tx).resumes.get(owner, resume)).revision == 2


async def test_U02_T07_transaction_failure_rolls_back(database):
    owner, _, resume, *_ = await graph(database)
    new_session = session_record()
    with pytest.raises(IntegrityError):
        async with database.transaction() as tx:
            repos = Repositories(tx)
            await repos.sessions.add(new_session)
            await repos.resumes.replace_working(owner, resume, 1, {"v": "rolled back"})
            await repos.resumes.add(owner, resume_record(owner))
    async with database.transaction() as tx:
        repos = Repositories(tx)
        with pytest.raises(ResourceNotFound):
            await repos.sessions.get(new_session.id)
        assert (await repos.resumes.get(owner, resume)).revision == 1


@pytest.mark.parametrize("demo", [False, True], ids=["U02_T08_custom", "U02_T09_demo"])
async def test_U02_T08_T09_session_cascade(database, demo):
    owner, other, resume, jd, flow = await graph(database, demo=demo)
    async with database.transaction() as tx:
        repos = Repositories(tx)
        children = [
            (
                repos.proposals,
                ProposedChange(
                    workflow_id=flow,
                    target_id="skills",
                    operation="add",
                    original_value=[],
                    proposed_value=["SQL"],
                    revision=1,
                ),
            ),
            (repos.confirmations, SkillConfirmation(workflow_id=flow, skill_id="sql")),
            (repos.analyses, ResumeAnalysis(workflow_id=flow, initial_score=50, current_score=50)),
            (repos.jobs, GenerationJob(workflow_id=flow, job_type="synthetic", input_revision=1)),
            (
                repos.exports,
                ExportFile(
                    workflow_id=flow,
                    document_revision=1,
                    format="pdf",
                    storage_key="synthetic/export",
                    expires_at=datetime.now(UTC) + timedelta(hours=1),
                ),
            ),
        ]
        for repo, child in children:
            await repo.add(owner, child)
            assert (await repo.get(owner, child.id)).workflow_id == flow
            with pytest.raises(ResourceNotFound):
                await repo.get(other, child.id)
        await repos.ai_usage.add(
            owner,
            AIUsage(
                session_id=owner,
                provider="mock",
                model="mock",
                token_counts={"input": 0},
                status="mock",
            ),
        )
        assert (await repos.jds.get_available(owner, jd)).id == jd
        await repos.sessions.delete(owner)
    async with database.transaction() as tx:
        repos = Repositories(tx)
        assert (await repos.sessions.get(other)).id == other
        for table in Base.metadata.sorted_tables:
            count = await tx.scalar(select(func.count()).select_from(table))
            assert count == (
                1 if table.name == "sessions" or (demo and table.name == "job_descriptions") else 0
            )
        if demo:
            assert (await repos.jds.get_available(other, jd)).source_type == "demo"
        with pytest.raises(ResourceNotFound):
            await repos.sessions.delete(owner)


@pytest.mark.parametrize(
    "field,value",
    [
        ("original_cdm", {"tampered": True}),
        ("protected_hash", "b" * 64),
        ("storage_key", "changed"),
        ("source_format", "pdf"),
        ("session_id", uuid4()),
        ("working_cdm", {"bypass_revision": True}),
        ("revision", 9),
    ],
)
async def test_snapshot_and_revision_guards(database, field, value):
    _, _, resume, *_ = await graph(database)
    with pytest.raises(IntegrityError):
        async with database.transaction() as tx:
            await tx.execute(update(Resume).where(Resume.id == resume).values(**{field: value}))


async def test_original_ORM_assignment_rejected(database):
    owner, _, resume, *_ = await graph(database)
    with pytest.raises(IntegrityError):
        async with database.transaction() as tx:
            stored = await Repositories(tx).resumes.get(owner, resume)
            stored.original_cdm = {"tamper": "ORM"}
            await tx.flush()


async def test_child_write_requires_owner(database):
    _, other, _, _, flow = await graph(database)
    async with database.transaction() as tx:
        with pytest.raises(ResourceNotFound):
            await Repositories(tx).jobs.add(
                other, GenerationJob(workflow_id=flow, job_type="forbidden", input_revision=1)
            )
        with pytest.raises(TypeError):
            OwnedRepository(tx, Session)
        with pytest.raises(TypeError):
            await Repositories(tx).resumes.add(other, session_record())


@pytest.mark.parametrize(
    "source_type,owned", [("demo", True), ("custom", False), ("invalid", False)]
)
async def test_invalid_JD_ownership(database, source_type, owned):
    owner, *_ = await graph(database)
    with pytest.raises(IntegrityError):
        async with database.transaction() as tx:
            tx.add(
                JobDescription(
                    session_id=owner if owned else None,
                    source_type=source_type,
                    raw_description="Synthetic",
                )
            )
            await tx.flush()


async def test_JD_and_workflow_ownership_cannot_transfer(database):
    owner, other, _, jd, flow = await graph(database)
    for model, record_id in [(JobDescription, jd), (Workflow, flow)]:
        with pytest.raises(IntegrityError):
            async with database.transaction() as tx:
                await tx.execute(
                    update(model).where(model.id == record_id).values(session_id=other)
                )


async def test_inactive_resume_cannot_be_modified(database):
    owner, _, resume, *_ = await graph(database)
    async with database.transaction() as tx:
        await tx.execute(update(Resume).where(Resume.id == resume).values(is_active=False))
    with pytest.raises(RevisionConflict):
        async with database.transaction() as tx:
            await Repositories(tx).resumes.replace_working(owner, resume, 1, {})


async def test_python_exception_and_cancellation_roll_back(database):
    for error in [RuntimeError, asyncio.CancelledError]:
        record = session_record()
        with pytest.raises(error):
            async with database.transaction() as tx:
                await Repositories(tx).sessions.add(record)
                raise error()
        async with database.transaction() as tx:
            with pytest.raises(ResourceNotFound):
                await Repositories(tx).sessions.get(record.id)


async def test_untrusted_JSON_is_data_and_detached_from_input(database):
    owner, _, resume, *_ = await graph(database)
    payload = {"skills": ["'); DROP TABLE sessions; --", "<script>alert(1)</script>"]}
    async with database.transaction() as tx:
        await Repositories(tx).resumes.replace_working(owner, resume, 1, payload)
        payload["skills"].append("later mutation")
    async with database.transaction() as tx:
        stored = await Repositories(tx).resumes.get(owner, resume)
        assert stored.working_cdm["skills"] == payload["skills"][:2]
        assert await tx.scalar(select(func.count()).select_from(Session)) == 2


@pytest.mark.parametrize(
    "kind",
    [
        "resume_revision",
        "resume_format",
        "resume_payload",
        "jd_version",
        "workflow_mode",
        "workflow_state",
        "proposal_revision",
        "confirmation_status",
        "analysis_score",
        "job_attempts",
        "export_format",
        "usage_latency",
        "session_hash",
    ],
)
async def test_invalid_persistence_values_rejected(database, kind):
    owner, _, resume, jd, flow = await graph(database)
    updates = {
        "resume_revision": (Resume, resume, {"revision": 0}),
        "resume_format": (Resume, resume, {"source_format": "exe"}),
        "resume_payload": (Resume, resume, {"working_cdm": [], "revision": 2}),
        "jd_version": (JobDescription, jd, {"version": 0}),
        "workflow_mode": (Workflow, flow, {"mode": "X"}),
        "workflow_state": (Workflow, flow, {"state": "unknown"}),
        "session_hash": (Session, owner, {"token_hash": "raw-token"}),
    }
    records = {
        "proposal_revision": ProposedChange(
            workflow_id=flow,
            target_id="skills",
            operation="add",
            original_value=[],
            proposed_value=[],
            revision=0,
        ),
        "confirmation_status": SkillConfirmation(
            workflow_id=flow, skill_id="sql", confirmation_status="invented"
        ),
        "analysis_score": ResumeAnalysis(workflow_id=flow, current_score=101),
        "job_attempts": GenerationJob(
            workflow_id=flow, job_type="test", input_revision=1, attempts=-1
        ),
        "export_format": ExportFile(
            workflow_id=flow,
            document_revision=1,
            format="exe",
            storage_key="test",
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        ),
        "usage_latency": AIUsage(
            session_id=owner, provider="mock", model="mock", latency=-1, status="mock"
        ),
    }
    with pytest.raises(IntegrityError):
        async with database.transaction() as tx:
            if kind in updates:
                model, record_id, values = updates[kind]
                await tx.execute(update(model).where(model.id == record_id).values(**values))
            else:
                tx.add(records[kind])
                await tx.flush()


async def test_concurrent_active_resume_uniqueness(database):
    async with database.transaction() as tx:
        owner = (await Repositories(tx).sessions.add(session_record())).id

    async def insert():
        async with database.transaction() as tx:
            return (await Repositories(tx).resumes.add(owner, resume_record(owner))).id

    results = await asyncio.gather(insert(), insert(), return_exceptions=True)
    assert sum(isinstance(result, IntegrityError) for result in results) == 1
    async with database.transaction() as tx:
        assert await tx.scalar(select(func.count()).select_from(Resume)) == 1
