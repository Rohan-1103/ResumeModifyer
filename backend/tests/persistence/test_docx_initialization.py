from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import pytest

from app.cdm.baseline import OriginalDocument
from app.cdm.codec import load_document
from app.cdm.persistence import initialize_document
from app.db.models import Resume, Session
from app.db.repositories import Repositories, ResourceNotFound, RevisionConflict
from app.parsing.service import parse_docx

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_real_docx_baseline_ownership_and_source_integrity(database, native_docx, tmp_path):
    source = native_docx()
    async with database.transaction() as tx:
        repos = Repositories(tx)
        owner = await repos.sessions.add(
            Session(token_hash=uuid4().hex * 2, expires_at=datetime.now(UTC) + timedelta(hours=24))
        )
        other = await repos.sessions.add(
            Session(token_hash=uuid4().hex * 2, expires_at=datetime.now(UTC) + timedelta(hours=24))
        )
        resume = await repos.resumes.add(
            owner.id,
            Resume(
                session_id=owner.id,
                source_format="docx",
                storage_key=f"{owner.id.hex}/{uuid4().hex}.docx",
                original_cdm=None,
                working_cdm=None,
                protected_hash=None,
                upload_metadata={"sha256": sha256(source).hexdigest(), "pages": None},
            ),
        )
        owner_id, other_id, resume_id = owner.id, other.id, resume.id
    result = await parse_docx(source, resume_id, tmp_path)
    assert result.status == "parsed"
    baseline = OriginalDocument(document=result.document)
    with pytest.raises(ResourceNotFound):
        async with database.transaction() as tx:
            await initialize_document(tx, other_id, resume_id, baseline)
    async with database.transaction() as tx:
        await initialize_document(tx, owner_id, resume_id, baseline)
    with pytest.raises(RevisionConflict):
        async with database.transaction() as tx:
            await initialize_document(tx, owner_id, resume_id, baseline)
    async with database.transaction() as tx:
        stored = await tx.get(Resume, resume_id)
        assert load_document(stored.original_cdm) == result.document
        assert stored.original_cdm == stored.working_cdm
        assert stored.protected_hash == baseline.protected_hash
        assert stored.upload_metadata["sha256"] == sha256(source).hexdigest()
