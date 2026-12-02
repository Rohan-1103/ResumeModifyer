import asyncio
import hashlib
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.db.models import (
    ExportFile,
    GenerationJob,
    JobDescription,
    PendingFileDeletion,
    ProposedChange,
    Resume,
    ResumeAnalysis,
    Session,
    SkillConfirmation,
    Workflow,
)
from app.db.repositories import Repositories, RevisionConflict
from app.main import create_app
from app.uploads.cleanup import drain
from app.uploads.service import MIME

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]
WRITE = {"X-Resume-Client": "web", "Origin": "http://localhost:3000"}


@pytest.fixture
def upload_app(database, pg_url, tmp_path):
    settings = Settings(
        _env_file=None,
        database_url=pg_url,
        app_env="test",
        temp_storage_path=tmp_path / "private",
        max_resume_file_size_mb=1,
    )
    return create_app(settings, database=database)


@pytest_asyncio.fixture
async def uploader(upload_app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=upload_app), base_url="http://test"
    ) as client:
        result = await client.post("/api/v1/sessions", headers=WRITE)
        assert result.status_code == 201
        yield client


async def send(client, data, kind="pdf", method="POST", expected=None, confirm=False, name=None):
    headers = {**WRITE, "Content-Type": MIME[kind], "X-Resume-Filename": name or f"resume.{kind}"}
    if expected:
        headers["X-Expected-Resume-ID"] = expected
    if confirm:
        headers["X-Confirm-Replacement"] = "true"
    return await client.request(
        method,
        "/api/v1/resumes/upload" if method == "POST" else "/api/v1/resumes/current",
        content=data,
        headers=headers,
    )


def blobs(app):
    return [p for p in app.state.storage.root.rglob("*") if p.is_file()]


@pytest.mark.parametrize("kind", ["pdf", "docx"], ids=["U04_T01_PDF", "U04_T02_DOCX"])
async def test_U04_T01_T02_valid_private_immutable_upload(
    uploader, upload_app, database, make_pdf, make_docx, kind
):
    data = make_pdf() if kind == "pdf" else make_docx()
    result = await send(uploader, data, kind, name=f"..%2F..%2Fresume.{kind}")
    assert result.status_code == 201, result.text
    record = result.json()["data"]["resume"]
    assert record["parse_status"] == "pending"
    assert record["upload"]["size_bytes"] == len(data)
    assert record["upload"]["sha256"] == hashlib.sha256(data).hexdigest()
    assert record["upload"]["filename"] == f"resume.{kind}"
    assert "LAYOUT_REVIEW_REQUIRED" in record["upload"]["warnings"]
    assert "storage_key" not in result.text and "private" not in result.text
    async with database.transaction() as tx:
        row = await tx.get(Resume, UUID(record["id"]))
        assert row.original_cdm is None and row.working_cdm is None and row.protected_hash is None
        assert upload_app.state.storage.path(row.storage_key).is_relative_to(
            upload_app.state.storage.root
        )
        assert await upload_app.state.storage.read(row.storage_key) == data
    original = await uploader.get("/api/v1/resumes/current/original")
    assert original.status_code == 200 and original.content == data
    assert original.headers["X-Content-Type-Options"] == "nosniff"
    assert original.headers["Cache-Control"] == "no-store"
    assert "attachment" in original.headers["Content-Disposition"]
    assert (await uploader.get("/api/v1/resumes/current")).json()["data"]["resume"]["id"] == record[
        "id"
    ]
    assert len(blobs(upload_app)) == 1


@pytest.mark.parametrize(
    "data,status",
    [(b"MZ executable", 422), (b"", 422), (b"%PDF-corrupt", 422)],
    ids=["U04_T03_executable", "U04_T05_empty", "U04_T06_corrupt"],
)
async def test_invalid_file_leaves_no_blob_or_record(uploader, upload_app, database, data, status):
    result = await send(uploader, data)
    assert result.status_code == status
    assert not blobs(upload_app)
    async with database.transaction() as tx:
        assert await tx.scalar(select(func.count()).select_from(Resume)) == 0


async def test_U04_T04_declared_and_streamed_limit(uploader, upload_app, database):
    result = await send(uploader, b"x" * (1024 * 1024 + 1))
    assert result.status_code == 413

    async def chunks():
        for _ in range(17):
            yield b"x" * 65536

    result = await send(uploader, chunks())
    assert result.status_code == 413
    assert not blobs(upload_app)


async def test_U04_T07_archive_bomb_rejected(uploader, upload_app, make_docx):
    result = await send(uploader, make_docx(extras={"bomb.txt": b"0" * (1024 * 1024)}), "docx")
    assert result.status_code == 422 and not blobs(upload_app)


async def test_U04_T09_replacement_context_JD_and_old_file_cleanup(
    uploader, upload_app, database, make_pdf
):
    first = (await send(uploader, make_pdf())).json()["data"]["resume"]
    old = UUID(first["id"])
    async with database.transaction() as tx:
        resume = await tx.get(Resume, old)
        owner = resume.session_id
        resume.original_cdm = {"synthetic": True}
        resume.working_cdm = {"synthetic": True}
        resume.protected_hash = "a" * 64
        await tx.flush()
        jd = JobDescription(session_id=owner, source_type="custom", raw_description="Synthetic JD")
        tx.add(jd)
        await tx.flush()
        repos = Repositories(tx)
        flow = await repos.workflows.add(
            owner, Workflow(session_id=owner, resume_id=old, jd_id=jd.id)
        )
        tx.add_all(
            [
                ProposedChange(
                    workflow_id=flow.id,
                    target_id="skills",
                    operation="add",
                    original_value=[],
                    proposed_value=[],
                    revision=1,
                ),
                SkillConfirmation(workflow_id=flow.id, skill_id="sql"),
                ResumeAnalysis(workflow_id=flow.id),
                GenerationJob(workflow_id=flow.id, job_type="mock", input_revision=1),
            ]
        )
        export_key = f"{owner.hex}/{uuid4().hex}.pdf"

        async def content():
            yield b"synthetic-export"

        await upload_app.state.storage.save(export_key, content())
        tx.add(
            ExportFile(
                workflow_id=flow.id,
                document_revision=1,
                format="pdf",
                storage_key=export_key,
                expires_at=(await tx.get(Session, owner)).expires_at,
            )
        )
        await tx.flush()
        jd_id = jd.id
    rejected = await send(uploader, make_pdf(pages=2), method="PUT", expected=str(old))
    assert (
        rejected.status_code == 409
        and rejected.json()["error"]["code"] == "REPLACEMENT_CONFIRMATION_REQUIRED"
    )
    result = await send(uploader, make_pdf(pages=2), method="PUT", expected=str(old), confirm=True)
    assert result.status_code == 200, result.text
    assert result.json()["data"]["resume"]["id"] != str(old)
    assert len(blobs(upload_app)) == 1
    async with database.transaction() as tx:
        assert await tx.get(Resume, old) is None
        for model in [
            Workflow,
            ProposedChange,
            SkillConfirmation,
            ResumeAnalysis,
            GenerationJob,
            ExportFile,
            PendingFileDeletion,
        ]:
            assert await tx.scalar(select(func.count()).select_from(model)) == 0
        assert await tx.get(JobDescription, jd_id) is not None
        assert (await tx.get(Session, owner)).selected_jd_id == jd_id
        assert await tx.scalar(select(func.count()).select_from(Resume)) == 1
    assert (await uploader.get("/api/v1/sessions/me")).json()["data"]["workspace"]["jd_id"] == str(
        jd_id
    )


async def test_U04_T10_failed_replacement_keeps_existing(uploader, upload_app, make_pdf):
    data = make_pdf()
    old = (await send(uploader, data)).json()["data"]["resume"]["id"]
    assert (await send(uploader, b"corrupt", method="PUT", expected=old)).status_code == 422
    assert (await uploader.get("/api/v1/resumes/current/original")).content == data
    assert len(blobs(upload_app)) == 1
    assert (await send(uploader, data)).status_code == 409
    assert (await send(uploader, data, method="PUT", expected=str(uuid4()))).status_code == 409
    assert (await send(uploader, data, method="PUT")).status_code == 409


async def test_U04_T11_cross_session_file_access(upload_app, uploader, make_pdf):
    old = (await send(uploader, make_pdf())).json()["data"]["resume"]["id"]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=upload_app), base_url="http://test"
    ) as other:
        assert (await other.get("/api/v1/resumes/current/original")).status_code == 401
        assert (await other.post("/api/v1/sessions", headers=WRITE)).status_code == 201
        result = await other.get(
            f"/api/v1/resumes/current/original?resume_id={old}", headers={"X-Session-ID": old}
        )
        assert result.status_code == 404
        assert (await send(other, make_pdf(), method="PUT", expected=old)).status_code == 409


async def test_U04_T12_storage_write_and_commit_failures(
    uploader, upload_app, database, make_pdf, monkeypatch
):
    original_save = upload_app.state.storage.save

    async def broken(*args):
        raise OSError("private-storage-secret")

    monkeypatch.setattr(upload_app.state.storage, "save", broken)
    result = await send(uploader, make_pdf())
    assert result.status_code == 503 and "private-storage-secret" not in result.text
    monkeypatch.setattr(upload_app.state.storage, "save", original_save)
    original_transaction = database.transaction

    @asynccontextmanager
    async def failed_commit():
        async with original_transaction() as tx:
            yield tx
            raise RuntimeError("private-commit-detail")

    monkeypatch.setattr(database, "transaction", failed_commit)
    result = await send(uploader, make_pdf())
    assert result.status_code == 500 and "set-cookie" not in result.headers
    assert not blobs(upload_app)
    async with original_transaction() as tx:
        assert await tx.scalar(select(func.count()).select_from(Resume)) == 0


async def test_durable_cleanup_retry_and_reset(
    uploader, upload_app, database, make_pdf, monkeypatch
):
    old = (await send(uploader, make_pdf())).json()["data"]["resume"]["id"]
    original_delete = upload_app.state.storage.delete

    async def unavailable(key):
        raise OSError("private-disk-error")

    monkeypatch.setattr(upload_app.state.storage, "delete", unavailable)
    result = await send(uploader, make_pdf(pages=2), method="PUT", expected=old)
    assert result.status_code == 200 and len(blobs(upload_app)) == 2
    async with database.transaction() as tx:
        assert await tx.scalar(select(func.count()).select_from(PendingFileDeletion)) == 1
    monkeypatch.setattr(upload_app.state.storage, "delete", original_delete)
    await drain(database, upload_app.state.storage)
    assert len(blobs(upload_app)) == 1
    assert (await uploader.delete("/api/v1/sessions/me", headers=WRITE)).status_code == 200
    assert not blobs(upload_app)


async def test_concurrent_replacements_require_current_ID(uploader, upload_app, database, make_pdf):
    old = (await send(uploader, make_pdf())).json()["data"]["resume"]["id"]
    token = uploader.cookies.get("resume_session")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=upload_app),
        base_url="http://test",
        headers={"Cookie": f"resume_session={token}"},
    ) as other:
        results = await asyncio.gather(
            send(uploader, make_pdf(pages=2), method="PUT", expected=old),
            send(other, make_pdf(pages=3), method="PUT", expected=old),
        )
    assert sorted(r.status_code for r in results) == [200, 409]
    assert len(blobs(upload_app)) == 1


async def test_pending_CDM_guards_and_initialization(uploader, database, make_pdf):
    id = UUID((await send(uploader, make_pdf())).json()["data"]["resume"]["id"])
    for values in [
        {"working_cdm": {"tamper": True}},
        {"revision": 2},
        {"upload_metadata": {"tamper": True}},
        {"original_cdm": {}, "working_cdm": {"changed": True}, "protected_hash": "a" * 64},
    ]:
        with pytest.raises(IntegrityError):
            async with database.transaction() as tx:
                await tx.execute(update(Resume).where(Resume.id == id).values(**values))
    with pytest.raises(RevisionConflict):
        async with database.transaction() as tx:
            item = await tx.get(Resume, id)
            await Repositories(tx).resumes.replace_working(item.session_id, id, 1, {})
    async with database.transaction() as tx:
        await tx.execute(
            update(Resume)
            .where(Resume.id == id)
            .values(
                original_cdm={"original": True},
                working_cdm={"original": True},
                protected_hash="a" * 64,
            )
        )
    with pytest.raises(IntegrityError):
        async with database.transaction() as tx:
            await tx.execute(
                update(Resume).where(Resume.id == id).values(original_cdm={"changed": True})
            )


@pytest.mark.parametrize(
    "headers,status",
    [
        ({"Content-Encoding": "gzip"}, 415),
        ({"Content-Type": "multipart/form-data"}, 415),
        ({"Content-Type": "text/plain"}, 415),
        ({"Content-Length": "bad"}, 400),
        ({"Content-Length": "999"}, 400),
        ({"X-Resume-Filename": "malware.exe"}, 415),
    ],
)
async def test_header_validation(uploader, upload_app, headers, status):
    result = await uploader.post(
        "/api/v1/resumes/upload",
        content=b"x",
        headers={
            **WRITE,
            "X-Resume-Filename": "resume.pdf",
            "Content-Type": "application/pdf",
            **headers,
        },
    )
    assert result.status_code == status
    assert not blobs(upload_app)


async def test_download_integrity_failure_is_safe(uploader, upload_app, make_pdf):
    await send(uploader, make_pdf())
    blobs(upload_app)[0].write_bytes(b"tampered")
    result = await uploader.get("/api/v1/resumes/current/original")
    assert result.status_code == 503 and "tampered" not in result.text


@pytest.mark.parametrize(
    "options,status",
    [
        ({"encrypted": True}, 422),
        ({"blank": True}, 415),
        ({"active": True}, 422),
        ({"pages": 11}, 422),
    ],
)
async def test_inspector_rejections_compensate_bytes(
    uploader, upload_app, make_pdf, options, status
):
    if options.get("blank"):
        upload_app.state.settings.ocr_enabled = False
    result = await send(uploader, make_pdf(**options))
    assert result.status_code == status
    assert not blobs(upload_app)


async def test_compensation_delete_failure_is_durably_queued(
    uploader, upload_app, database, monkeypatch
):
    original = upload_app.state.storage.delete

    async def unavailable(key):
        raise OSError("temporary-file-delete-failure")

    monkeypatch.setattr(upload_app.state.storage, "delete", unavailable)
    result = await send(uploader, b"bad")
    assert result.status_code == 422 and len(blobs(upload_app)) == 1
    async with database.transaction() as tx:
        assert await tx.scalar(select(func.count()).select_from(Resume)) == 0
        assert await tx.scalar(select(func.count()).select_from(PendingFileDeletion)) == 1
    monkeypatch.setattr(upload_app.state.storage, "delete", original)
    await drain(database, upload_app.state.storage)
    assert not blobs(upload_app)


async def test_slow_upload_is_bounded(uploader, upload_app):
    upload_app.state.settings.resume_upload_timeout_seconds = 0.02

    async def slow():
        yield b"partial"
        await asyncio.sleep(10)

    result = await send(uploader, slow())
    assert result.status_code == 504 and not blobs(upload_app)


async def test_U08_scan_is_pending_and_not_a_verified_baseline(
    uploader, upload_app, database, scanned_pdf
):
    result = await send(uploader, scanned_pdf())
    assert result.status_code == 201
    resume = result.json()["data"]["resume"]
    assert resume["parse_status"] == "pending"
    assert "OCR_REQUIRED" in resume["upload"]["warnings"]
    assert resume["upload"]["pages"] == 1
    async with database.transaction() as tx:
        record = await tx.get(Resume, UUID(resume["id"]))
        assert record.original_cdm is record.working_cdm is record.protected_hash is None


async def test_selected_JD_must_belong_to_session(uploader, database):
    from datetime import UTC, datetime, timedelta

    owner = UUID((await uploader.get("/api/v1/sessions/me")).json()["data"]["session"]["id"])
    async with database.transaction() as tx:
        stranger = await Repositories(tx).sessions.add(
            Session(token_hash=uuid4().hex * 2, expires_at=datetime.now(UTC) + timedelta(hours=1))
        )
        jd = JobDescription(
            source_type="custom", session_id=stranger.id, raw_description="Synthetic"
        )
        tx.add(jd)
        await tx.flush()
        other_jd = jd.id
    with pytest.raises(IntegrityError):
        async with database.transaction() as tx:
            await tx.execute(
                update(Session).where(Session.id == owner).values(selected_jd_id=other_jd)
            )


async def test_downgrade_refuses_pending_original(uploader, database, make_pdf, pg_url):
    import os
    import subprocess
    import sys
    from pathlib import Path

    id = UUID((await send(uploader, make_pdf())).json()["data"]["resume"]["id"])
    result = await asyncio.to_thread(
        subprocess.run,
        [sys.executable, "-m", "alembic", "downgrade", "0001"],
        cwd=Path(__file__).resolve().parents[2],
        env={**os.environ, "DATABASE_URL": pg_url},
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode != 0 and "Remove pending uploads before downgrade" in result.stderr
    async with database.transaction() as tx:
        assert (await tx.get(Resume, id)).original_cdm is None
