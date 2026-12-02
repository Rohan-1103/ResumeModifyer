"""Read-only owned guard adapters. Future writers must revalidate under their atomic CAS."""

import hmac
from typing import cast
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.cdm.baseline import OriginalDocument, protected_digest
from app.cdm.codec import CDMValidationError, load_document
from app.cdm.models import Document
from app.db.repositories import Repositories, ResourceNotFound
from app.protection.contracts import Mode, OperationBatch, ProtectionCheck
from app.protection.service import Guard, ProtectionError, checked_batch


async def owned_guard(
    transaction: AsyncSession, owner_id: UUID, workflow_id: UUID, expected_revision: int
) -> Guard:
    repositories = Repositories(transaction)
    workflow = await repositories.workflows.get(owner_id, workflow_id)
    resume = await repositories.resumes.get(owner_id, workflow.resume_id)
    if not workflow.is_active or not resume.is_active:
        raise ResourceNotFound
    if workflow.mode not in {"A", "B"}:
        raise ProtectionError("INVALID_MODIFICATION_MODE")
    if resume.original_cdm is None or resume.working_cdm is None or resume.protected_hash is None:
        raise ProtectionError("ORIGINAL_BASELINE_UNAVAILABLE")
    try:
        original = load_document(resume.original_cdm)
        current = load_document(resume.working_cdm)
    except CDMValidationError:
        raise ProtectionError("INVALID_PROTECTION_DOCUMENT") from None
    if (
        original.revision != 1
        or original.document_id != resume.id
        or current.document_id != resume.id
    ):
        raise ProtectionError("INVALID_ORIGINAL_BASELINE")
    if (
        original.source_format != resume.source_format
        or original.source_sha256 != resume.upload_metadata.get("sha256")
        or original.source_format == "pdf"
        and len(original.layout.pages) != resume.upload_metadata.get("pages")
    ):
        raise ProtectionError("INVALID_ORIGINAL_BASELINE")
    if not hmac.compare_digest(protected_digest(original), resume.protected_hash):
        raise ProtectionError("ORIGINAL_BASELINE_CHANGED")
    if resume.revision != current.revision or resume.revision != expected_revision:
        raise ProtectionError("REVISION_CONFLICT")
    return Guard.create(
        OriginalDocument(document=original), current, cast(Mode, workflow.mode), expected_revision
    )


async def validate_owned_operations(
    transaction: AsyncSession, owner_id: UUID, workflow_id: UUID, batch: OperationBatch
) -> ProtectionCheck:
    batch = checked_batch(batch)
    guard = await owned_guard(transaction, owner_id, workflow_id, batch.revision)
    return guard.operations(batch)


async def validate_owned_document(
    transaction: AsyncSession,
    owner_id: UUID,
    workflow_id: UUID,
    candidate: Document,
    expected_revision: int,
) -> ProtectionCheck:
    guard = await owned_guard(transaction, owner_id, workflow_id, expected_revision)
    return guard.completed(candidate)
