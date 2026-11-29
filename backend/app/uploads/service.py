import asyncio
import hashlib
import re
import unicodedata
from collections.abc import AsyncIterable
from urllib.parse import unquote
from uuid import uuid4

from sqlalchemy import delete, select

from app.core.config import Settings
from app.db.database import Database
from app.db.models import Resume, Workflow
from app.sessions.context import SessionContext
from app.uploads.cleanup import compensate, drain, enqueue_session_files
from app.uploads.errors import UploadError, invalid, too_large
from app.uploads.inspection import inspect_document
from app.uploads.storage import StorageProvider

MIME = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def filename(value: str) -> tuple[str, str]:
    try:
        decoded = unquote(value, errors="strict")
    except UnicodeError:
        raise UploadError(
            400, "INVALID_INPUT", "Filename must be valid UTF-8 percent encoding."
        ) from None
    name = decoded.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(c for c in name if not unicodedata.category(c).startswith("C")).strip()
    if not name or len(name) > 240 or re.search(r"\.(pdf|docx)$", name, re.I) is None:
        raise UploadError(415, "UNSUPPORTED_FILE_TYPE", "Use a .pdf or .docx filename.")
    return name, name.rsplit(".", 1)[-1].lower()


async def accept(
    context: SessionContext,
    database: Database,
    storage: StorageProvider,
    settings: Settings,
    content: AsyncIterable[bytes],
    name: str,
    mime: str,
    declared_size: int | None,
    replacing: bool,
    expected: str | None,
    confirmed: bool,
) -> Resume:
    safe_name, kind = filename(name)
    if mime not in {MIME[kind], "application/octet-stream"}:
        raise UploadError(
            415, "UNSUPPORTED_FILE_TYPE", "Send raw PDF/DOCX bytes with the matching Content-Type."
        )
    maximum = settings.max_resume_file_size_mb * 1024 * 1024
    if declared_size is not None and declared_size > maximum:
        raise too_large()
    transaction = context.transaction
    current = await transaction.scalar(
        select(Resume).where(Resume.session_id == context.record.id, Resume.is_active.is_(True))
    )
    if (current is not None and not replacing) or (
        replacing and (current is None or expected != str(current.id))
    ):
        raise UploadError(
            409,
            "REVISION_CONFLICT",
            "Retrieve the current resume before uploading or replacing it.",
        )
    if (
        replacing
        and not confirmed
        and await transaction.scalar(
            select(Workflow.id).where(
                Workflow.session_id == context.record.id, Workflow.is_active.is_(True)
            )
        )
        is not None
    ):
        raise UploadError(
            409,
            "REPLACEMENT_CONFIRMATION_REQUIRED",
            "Confirm replacement of the current tailoring workflow.",
        )
    key = f"{context.record.id.hex}/{uuid4().hex}.{kind}"
    digest, size = hashlib.sha256(), 0

    async def bounded() -> AsyncIterable[bytes]:
        nonlocal size
        async for chunk in content:
            size += len(chunk)
            if size > maximum:
                raise too_large()
            digest.update(chunk)
            yield chunk

    try:
        async with asyncio.timeout(settings.resume_upload_timeout_seconds):
            await storage.save(key, bounded())
    except TimeoutError:
        raise UploadError(
            504, "PROCESSING_TIMEOUT", "Resume upload timed out. Retry the upload."
        ) from None
    context.after_rollback.append(lambda: compensate(database, storage, key))
    if not size:
        raise invalid("Resume is empty. Select a nonempty PDF or DOCX.")
    if declared_size is not None and declared_size != size:
        raise UploadError(400, "INVALID_INPUT", "Content-Length does not match the uploaded bytes.")
    inspection = await inspect_document(await storage.read(key), kind, settings)
    if current is not None:
        selected = await transaction.scalar(
            select(Workflow.jd_id).where(
                Workflow.resume_id == current.id, Workflow.is_active.is_(True)
            )
        )
        if selected is not None:
            context.record.selected_jd_id = selected
        await enqueue_session_files(transaction, context.record.id)
        # Deleting resumes cascades workflows, analyses, approvals, jobs and exports; JDs survive.
        await transaction.execute(delete(Resume).where(Resume.session_id == context.record.id))
    record = Resume(
        session_id=context.record.id,
        source_format=kind,
        storage_key=key,
        original_cdm=None,
        working_cdm=None,
        protected_hash=None,
        upload_metadata={
            "filename": safe_name,
            "size_bytes": size,
            "sha256": digest.hexdigest(),
            "mime_type": MIME[kind],
            **inspection.model_dump(),
        },
    )
    transaction.add(record)
    await transaction.flush()
    context.after_commit.append(lambda: drain(database, storage))
    return record
