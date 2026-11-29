"""Durable deletion intent; failures remain queued rather than losing file ownership metadata."""

import asyncio
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.database import Database
from app.db.models import ExportFile, PendingFileDeletion, Resume, Workflow
from app.uploads.storage import LocalStorage, StorageProvider


async def enqueue(transaction: AsyncSession, key: str) -> None:
    await transaction.execute(
        insert(PendingFileDeletion).values(storage_key=key).on_conflict_do_nothing()
    )


async def drain(database: Database, storage: StorageProvider) -> None:
    try:
        async with database.transaction() as transaction:
            rows = (
                await transaction.scalars(
                    select(PendingFileDeletion).with_for_update(skip_locked=True).limit(100)
                )
            ).all()
            for row in rows:
                try:
                    await storage.delete(row.storage_key)
                except (OSError, ValueError):
                    continue
                await transaction.delete(row)
    except SQLAlchemyError:
        # Intent is already durable. A later explicit retry can finish deletion.
        return


async def compensate(database: Database, storage: StorageProvider, key: str) -> None:
    try:
        await storage.delete(key)
    except (OSError, ValueError):
        async with database.transaction() as transaction:
            await enqueue(transaction, key)


async def enqueue_session_files(transaction: AsyncSession, owner: UUID) -> None:
    keys = list(
        await transaction.scalars(select(Resume.storage_key).where(Resume.session_id == owner))
    )
    keys.extend(
        await transaction.scalars(
            select(ExportFile.storage_key)
            .join(Workflow, ExportFile.workflow_id == Workflow.id)
            .where(Workflow.session_id == owner)
        )
    )
    for key in keys:
        await enqueue(transaction, key)


async def main() -> None:
    settings = Settings()
    database = Database(settings)
    try:
        await drain(
            database,
            LocalStorage(
                settings.temp_storage_path, settings.max_resume_file_size_mb * 1024 * 1024
            ),
        )
    finally:
        await database.close()


if __name__ == "__main__":
    asyncio.run(main())
