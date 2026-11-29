from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.cdm.baseline import OriginalDocument
from app.cdm.codec import CDMValidationError, document_data, load_document
from app.db.models import Resume
from app.db.repositories import ResourceNotFound, ResumeRepository, RevisionConflict


async def initialize_document(
    transaction: AsyncSession, owner_id: UUID, resume_id: UUID, baseline: OriginalDocument
) -> None:
    document = load_document(document_data(baseline.document))
    if document.revision != 1 or document.document_id != resume_id:
        raise CDMValidationError("DOCUMENT_ID_OR_REVISION_MISMATCH")
    row = await ResumeRepository(transaction).get(owner_id, resume_id)
    if not row.is_active:
        raise ResourceNotFound
    if (
        document.source_format != row.source_format
        or document.source_sha256 != row.upload_metadata.get("sha256")
    ):
        raise CDMValidationError("SOURCE_IDENTITY_MISMATCH")
    if document.source_format == "pdf" and len(document.layout.pages) != row.upload_metadata.get(
        "pages"
    ):
        raise CDMValidationError("SOURCE_PAGE_COUNT_MISMATCH")
    payload = document_data(document)
    protected = OriginalDocument(document=document).protected_hash
    result = await transaction.execute(
        update(Resume)
        .where(
            Resume.id == resume_id,
            Resume.session_id == owner_id,
            Resume.is_active.is_(True),
            Resume.revision == 1,
            Resume.original_cdm.is_(None),
        )
        .values(original_cdm=payload, working_cdm=document_data(document), protected_hash=protected)
        .returning(Resume.id)
    )
    if result.scalar_one_or_none() is None:
        raise RevisionConflict
