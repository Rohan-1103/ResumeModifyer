import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.cdm.baseline import OriginalDocument, advance_revision
from app.cdm.codec import document_data, load_document
from app.cdm.persistence import initialize_document
from app.db.models import JobDescription, Resume, Session, Workflow
from app.db.repositories import Repositories, ResourceNotFound
from app.protection.contracts import ContentIntent
from app.protection.persistence import validate_owned_document, validate_owned_operations
from app.protection.service import ProtectionError
from tests.protection_helpers import batch, candidate_text

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def seed_values(doc, change):
    values = {}
    if change == "inactive_resume":
        values = {"is_active": False}
    elif change == "pending":
        values = {"original_cdm": None, "working_cdm": None, "protected_hash": None}
    elif change == "original_invalid":
        values = {"original_cdm": {"not": "a CDM"}}
    elif change == "working_invalid":
        values = {"working_cdm": {"not": "a CDM"}}
    elif change == "original_revision":
        values = {"original_cdm": document_data(doc.model_copy(update={"revision": 2}))}
    elif change == "original_identity":
        values = {"original_cdm": document_data(doc.model_copy(update={"document_id": uuid4()}))}
    elif change == "source":
        values = {"upload_metadata": {"sha256": "f" * 64, "pages": 1}}
    elif change == "page_count":
        values = {"upload_metadata": {"sha256": doc.source_sha256, "pages": 2}}
    elif change == "hash":
        values = {"protected_hash": "0" * 64}
    elif change == "revision":
        values = {"revision": 2}
    elif change == "working_content":
        values = {"working_cdm": document_data(candidate_text(doc, "job_title", "Tampered job"))}
    return values


async def graph(database, document, mode="B", seed=None):
    async with database.transaction() as tx:
        repos = Repositories(tx)
        owner = await repos.sessions.add(
            Session(token_hash=uuid4().hex * 2, expires_at=datetime.now(UTC) + timedelta(hours=24))
        )
        other = await repos.sessions.add(
            Session(token_hash=uuid4().hex * 2, expires_at=datetime.now(UTC) + timedelta(hours=24))
        )
        resume_id = uuid4()
        document = document.model_copy(update={"document_id": resume_id})
        values = dict(
            id=resume_id,
            session_id=owner.id,
            source_format="pdf",
            storage_key=f"{owner.id.hex}/{uuid4().hex}.pdf",
            original_cdm=None,
            working_cdm=None,
            protected_hash=None,
            upload_metadata={"sha256": document.source_sha256, "pages": 1},
        )
        if seed is not None:
            # Corrupt initial fixture for defensive reads; immutable triggers remain enabled.
            original = OriginalDocument(document=document)
            values.update(
                original_cdm=document_data(document),
                working_cdm=document_data(document),
                protected_hash=original.protected_hash,
            )
            values.update(seed_values(document, seed))
        resume = await repos.resumes.add(owner.id, Resume(**values))
        if seed is None:
            await initialize_document(tx, owner.id, resume.id, OriginalDocument(document=document))
        jd = await repos.jds.add(
            owner.id,
            JobDescription(
                session_id=owner.id, source_type="custom", raw_description="Synthetic JD"
            ),
        )
        workflow = await repos.workflows.add(
            owner.id,
            Workflow(
                session_id=owner.id,
                resume_id=resume.id,
                jd_id=jd.id,
                mode=None if seed == "mode" else mode,
                is_active=seed != "inactive_workflow",
            ),
        )
        return owner.id, other.id, resume.id, workflow.id, document


async def test_owned_checks_never_persist_or_approve(database, protected_document):
    owner, _, resume, flow, doc = await graph(database, protected_document)
    candidate = candidate_text(doc, "summary_text", "Proposed summary")
    async with database.transaction() as tx:
        before = await Repositories(tx).resumes.get(owner, resume)
        snapshots = (
            before.original_cdm,
            before.working_cdm,
            before.protected_hash,
            before.revision,
        )
        result = await validate_owned_document(tx, owner, flow, candidate, 1)
        assert result.protection_passed and not result.grants_edit_permission
        op = batch(doc, ContentIntent(operation="replace_content", target_id="skill_text"))
        assert (await validate_owned_operations(tx, owner, flow, op)).protection_passed
        await tx.refresh(before)
        assert (
            before.original_cdm,
            before.working_cdm,
            before.protected_hash,
            before.revision,
        ) == snapshots


async def test_server_mode_and_owner_are_authoritative(database, protected_document):
    owner, other, _, flow, doc = await graph(database, protected_document, mode="A")
    candidate = candidate_text(doc, "summary_text", "Proposed summary")
    async with database.transaction() as tx:
        with pytest.raises(ResourceNotFound):
            await validate_owned_document(tx, other, flow, candidate, 1)
        with pytest.raises(ProtectionError, match="PROTECTED_CONTENT_CHANGED"):
            await validate_owned_document(tx, owner, flow, candidate, 1)
        with pytest.raises(ProtectionError, match="PROTECTED_OPERATION"):
            await validate_owned_operations(
                tx,
                owner,
                flow,
                batch(doc, ContentIntent(operation="replace_content", target_id="summary_text")),
            )


@pytest.mark.parametrize(
    "change,code",
    [
        ("inactive_resume", "not_found"),
        ("inactive_workflow", "not_found"),
        ("mode", "INVALID_MODIFICATION_MODE"),
        ("pending", "ORIGINAL_BASELINE_UNAVAILABLE"),
        ("original_invalid", "INVALID_PROTECTION_DOCUMENT"),
        ("working_invalid", "INVALID_PROTECTION_DOCUMENT"),
        ("original_revision", "INVALID_ORIGINAL_BASELINE"),
        ("original_identity", "INVALID_ORIGINAL_BASELINE"),
        ("source", "INVALID_ORIGINAL_BASELINE"),
        ("page_count", "INVALID_ORIGINAL_BASELINE"),
        ("hash", "ORIGINAL_BASELINE_CHANGED"),
        ("revision", "REVISION_CONFLICT"),
        ("working_content", "PROTECTED_CONTENT_CHANGED"),
    ],
)
async def test_stored_tampering_and_inactive_inputs_denied(
    database, protected_document, change, code
):
    owner, _, resume, flow, doc = await graph(database, protected_document, seed=change)
    async with database.transaction() as tx:
        if code == "not_found":
            with pytest.raises(ResourceNotFound):
                await validate_owned_document(tx, owner, flow, doc, 1)
        else:
            with pytest.raises(ProtectionError, match=code):
                await validate_owned_document(tx, owner, flow, doc, 1)


async def test_revision_advance_invalidates_late_validation(database, protected_document):
    owner, _, resume, flow, doc = await graph(database, protected_document)
    ready = asyncio.Event()
    advanced = asyncio.Event()

    async def late_result():
        ready.set()
        await advanced.wait()
        async with database.transaction() as tx:
            with pytest.raises(ProtectionError, match="REVISION_CONFLICT"):
                await validate_owned_operations(
                    tx,
                    owner,
                    flow,
                    batch(doc, ContentIntent(operation="replace_content", target_id="skill_text")),
                )

    async def writer():
        await ready.wait()
        async with database.transaction() as tx:
            newer = advance_revision(doc, 1)
            await Repositories(tx).resumes.replace_working(owner, resume, 1, document_data(newer))
        advanced.set()

    await asyncio.gather(late_result(), writer())
    async with database.transaction() as tx:
        row = await Repositories(tx).resumes.get(owner, resume)
        current = load_document(row.working_cdm)
        assert (await validate_owned_document(tx, owner, flow, current, 2)).revision == 2
        assert row.original_cdm == document_data(doc)
