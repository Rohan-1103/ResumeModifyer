import asyncio
import hashlib
import json
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

from app.cdm.baseline import OriginalDocument, advance_revision
from app.cdm.codec import CDMValidationError, document_data, load_document
from app.cdm.persistence import initialize_document
from app.core.config import Settings
from app.db.models import Resume, Session
from app.db.repositories import Repositories, ResourceNotFound, RevisionConflict
from app.main import create_app
from app.sessions.service import hash_token

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/cdm"


async def pending(database, make_pdf, make_docx, kind="pdf"):
    token = secrets.token_urlsafe(32)
    source = make_pdf() if kind == "pdf" else make_docx()
    digest = hashlib.sha256(source).hexdigest()
    async with database.transaction() as tx:
        repos = Repositories(tx)
        owner = await repos.sessions.add(
            Session(
                token_hash=hash_token(token), expires_at=datetime.now(UTC) + timedelta(hours=24)
            )
        )
        other = await repos.sessions.add(
            Session(token_hash=uuid4().hex * 2, expires_at=datetime.now(UTC) + timedelta(hours=24))
        )
        resume = await repos.resumes.add(
            owner.id,
            Resume(
                session_id=owner.id,
                source_format=kind,
                storage_key=f"{owner.id.hex}/{uuid4().hex}.{kind}",
                original_cdm=None,
                working_cdm=None,
                protected_hash=None,
                upload_metadata={"sha256": digest, "pages": 1 if kind == "pdf" else None},
            ),
        )
        ids = (owner.id, other.id, resume.id)
    payload = json.loads((FIXTURES / f"{kind}.json").read_text(encoding="utf-8"))
    payload.update(document_id=str(ids[2]), source_sha256=digest)
    return (*ids, OriginalDocument(document=load_document(payload)), token)


@pytest.mark.parametrize("kind", ["pdf", "docx"])
async def test_valid_baseline_initializes_detached_JSONB(database, make_pdf, make_docx, kind):
    owner, _, id, baseline, _ = await pending(database, make_pdf, make_docx, kind)
    async with database.transaction() as tx:
        tracked = await tx.get(Resume, id)
        await initialize_document(tx, owner, id, baseline)
        assert tracked.original_cdm == tracked.working_cdm == document_data(baseline.document)
        assert tracked.original_cdm is not tracked.working_cdm
    async with database.transaction() as tx:
        row = await tx.get(Resume, id)
        assert load_document(row.original_cdm) == baseline.document
        assert row.protected_hash == baseline.protected_hash and row.revision == 1
        assert row.upload_metadata["sha256"] == baseline.document.source_sha256


async def test_wrong_owner_and_repeated_initialization_denied(database, make_pdf, make_docx):
    owner, other, id, baseline, _ = await pending(database, make_pdf, make_docx)
    with pytest.raises(ResourceNotFound):
        async with database.transaction() as tx:
            await initialize_document(tx, other, id, baseline)
    async with database.transaction() as tx:
        await initialize_document(tx, owner, id, baseline)
    with pytest.raises(RevisionConflict):
        async with database.transaction() as tx:
            await initialize_document(tx, owner, id, baseline)


@pytest.mark.parametrize(
    "mismatch", ["document_id", "revision", "source_hash", "format", "page_count"]
)
async def test_source_identity_is_bound_to_upload(database, make_pdf, make_docx, mismatch):
    owner, _, id, baseline, _ = await pending(database, make_pdf, make_docx)
    data = document_data(baseline.document)
    if mismatch == "document_id":
        data["document_id"] = str(uuid4())
    elif mismatch == "source_hash":
        data["source_sha256"] = "f" * 64
    elif mismatch == "format":
        data = json.loads((FIXTURES / "docx.json").read_text(encoding="utf-8"))
        data.update(document_id=str(id), source_sha256=baseline.document.source_sha256)
    elif mismatch == "page_count":
        second = json.loads(json.dumps(data["layout"]["pages"][0]))
        second["page_number"] = 2
        second["columns"][0]["column_id"] = "col_second"
        data["layout"]["pages"].append(second)
    if mismatch == "revision":
        candidate = OriginalDocument.model_construct(
            document=advance_revision(baseline.document, 1)
        )
    else:
        candidate = OriginalDocument(document=load_document(data))
    with pytest.raises(CDMValidationError):
        async with database.transaction() as tx:
            await initialize_document(tx, owner, id, candidate)
    async with database.transaction() as tx:
        assert (await tx.get(Resume, id)).original_cdm is None


async def test_inactive_resume_cannot_accept_late_baseline(database, make_pdf, make_docx):
    owner, _, id, baseline, _ = await pending(database, make_pdf, make_docx)
    async with database.transaction() as tx:
        await tx.execute(update(Resume).where(Resume.id == id).values(is_active=False))
    with pytest.raises(ResourceNotFound):
        async with database.transaction() as tx:
            await initialize_document(tx, owner, id, baseline)


async def test_failed_caller_transaction_leaves_pending_state(database, make_pdf, make_docx):
    owner, _, id, baseline, _ = await pending(database, make_pdf, make_docx)
    with pytest.raises(RuntimeError):
        async with database.transaction() as tx:
            await initialize_document(tx, owner, id, baseline)
            raise RuntimeError("synthetic rollback")
    async with database.transaction() as tx:
        row = await tx.get(Resume, id)
        assert row.original_cdm is None and row.working_cdm is None and row.protected_hash is None
        assert row.revision == 1


async def test_concurrent_initialization_has_exactly_one_winner(database, make_pdf, make_docx):
    owner, _, id, baseline, _ = await pending(database, make_pdf, make_docx)
    barrier = asyncio.Event()
    started = 0

    async def initialize():
        nonlocal started
        async with database.transaction() as tx:
            assert (await tx.get(Resume, id)).original_cdm is None
            started += 1
            if started == 2:
                barrier.set()
            await asyncio.wait_for(barrier.wait(), 10)
            await initialize_document(tx, owner, id, baseline)

    results = await asyncio.gather(initialize(), initialize(), return_exceptions=True)
    assert results.count(None) == 1
    assert sum(isinstance(value, RevisionConflict) for value in results) == 1
    async with database.transaction() as tx:
        assert (await tx.get(Resume, id)).original_cdm == document_data(baseline.document)


@pytest.mark.parametrize("field", ["original_cdm", "protected_hash", "upload_metadata"])
async def test_U05_T10_database_original_remains_immutable(database, make_pdf, make_docx, field):
    owner, _, id, baseline, _ = await pending(database, make_pdf, make_docx)
    async with database.transaction() as tx:
        await initialize_document(tx, owner, id, baseline)
    value = "b" * 64 if field == "protected_hash" else {"tampered": True}
    with pytest.raises(IntegrityError):
        async with database.transaction() as tx:
            await tx.execute(update(Resume).where(Resume.id == id).values(**{field: value}))
    async with database.transaction() as tx:
        assert (await tx.get(Resume, id)).original_cdm == document_data(baseline.document)


async def test_existing_current_metadata_reports_initialized_without_exposing_CDM(
    database, pg_url, make_pdf, make_docx
):
    owner, _, id, baseline, token = await pending(database, make_pdf, make_docx)
    async with database.transaction() as tx:
        await initialize_document(tx, owner, id, baseline)
    app = create_app(
        Settings(_env_file=None, database_url=pg_url, app_env="test"), database=database
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        result = await client.get(
            "/api/v1/resumes/current", headers={"Cookie": f"resume_session={token}"}
        )
        assert result.status_code == 200
        assert result.json()["data"]["resume"]["parse_status"] == "initialized"
        assert "original_cdm" not in result.text and "Built synthetic tools" not in result.text
