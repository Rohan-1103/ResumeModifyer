from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import pytest

from app.cdm.baseline import OriginalDocument
from app.cdm.codec import dump_document, load_document
from app.cdm.persistence import initialize_document
from app.db.models import Resume, Session
from app.db.repositories import Repositories
from app.parsing.docx import extract_docx
from app.reconstruction.service import build_layout, validate_layout

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_reconstruction_cannot_rewrite_persisted_baseline(database, native_docx):
    def build(doc):
        doc.add_paragraph("Experience")
        doc.add_paragraph("Protected exact original 2020-2024")
        doc.add_paragraph("Skills")
        doc.add_paragraph("Protected experience subheading")

    source = native_docx(build)
    async with database.transaction() as tx:
        repos = Repositories(tx)
        owner = await repos.sessions.add(
            Session(token_hash=uuid4().hex * 2, expires_at=datetime.now(UTC) + timedelta(hours=24))
        )
        record = await repos.resumes.add(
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
        resume_id, owner_id = record.id, owner.id
    original = OriginalDocument(document=extract_docx(source, resume_id).document)
    async with database.transaction() as tx:
        await initialize_document(tx, owner_id, resume_id, original)
    async with database.transaction() as tx:
        record = await tx.get(Resume, resume_id)
        before = (record.original_cdm, record.working_cdm, record.protected_hash, record.revision)
        document = load_document(record.original_cdm)
        result = build_layout(document)
        validate_layout(document, result)
        assert not result.grants_edit_permission
        assert result.status == "needs_review"
        assert result.pages[0].blocks == document.sections[0].blocks
        assert dump_document(document) == original.canonical_json
        await tx.refresh(record)
        assert (
            record.original_cdm,
            record.working_cdm,
            record.protected_hash,
            record.revision,
        ) == before
