import asyncio
import os
import threading
from pathlib import Path
from uuid import uuid4

import pytest
from defusedxml.common import DefusedXmlException

from app.uploads.errors import UploadError
from app.uploads.inspection import inspect_document
from app.uploads.service import filename
from app.uploads.storage import LocalStorage
from app.uploads.worker import docx, pdf


@pytest.mark.asyncio
async def test_cancellation_during_file_open_closes_and_removes_blob(tmp_path, monkeypatch):
    storage = LocalStorage(tmp_path / "private", 100)
    key = f"{uuid4().hex}/{uuid4().hex}.pdf"
    path = storage.path(key)
    started, release = threading.Event(), threading.Event()
    descriptors = []
    original_open = os.open

    def delayed_open(name, flags, mode=0o777, **kwargs):
        if Path(name) == path:
            started.set()
            assert release.wait(5)
        descriptor = original_open(name, flags, mode, **kwargs)
        descriptors.append(descriptor)
        return descriptor

    async def content():
        yield b"synthetic"

    monkeypatch.setattr(os, "open", delayed_open)
    task = asyncio.create_task(storage.save(key, content()))
    try:
        assert await asyncio.to_thread(started.wait, 5)
        task.cancel()
        await asyncio.sleep(0)
        assert not task.done()
    finally:
        release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not path.exists() and len(descriptors) == 1
    with pytest.raises(OSError):
        os.fstat(descriptors[0])


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/package/2006/relationships"

pytestmark = pytest.mark.unit
LIMITS = {"pages": 10, "expanded": 50 * 1024 * 1024, "entries": 1000, "ratio": 100}


def test_U04_T01_pdf_inspection(tmp_path, make_pdf):
    path = tmp_path / "file.pdf"
    path.write_bytes(make_pdf(pages=2))
    assert pdf(path, LIMITS) == {
        "pages": 2,
        "declared_pages": None,
        "warnings": ["LAYOUT_REVIEW_REQUIRED"],
    }


@pytest.mark.parametrize(
    "options,error",
    [
        ({"blank": True}, "SCANNED_PDF"),
        ({"encrypted": True}, "ENCRYPTED"),
        ({"pages": 11}, "INVALID_PAGES_OR_STRUCTURE"),
        ({"active": True}, "ACTIVE_CONTENT"),
    ],
)
def test_U04_T06_pdf_unsupported_features(tmp_path, make_pdf, options, error):
    path = tmp_path / "file.pdf"
    path.write_bytes(make_pdf(**options))
    assert pdf(path, LIMITS)["error"] == error


def test_U04_T02_docx_advisory_page_count(tmp_path, make_docx):
    path = tmp_path / "file.docx"
    path.write_bytes(make_docx())
    result = docx(path, LIMITS)
    assert result["pages"] is None and result["declared_pages"] == 1
    assert "DOCX_PAGE_COUNT_UNVERIFIED" in result["warnings"]


@pytest.mark.parametrize(
    "extra,error",
    [
        ({"../escape.xml": b"x"}, "UNSAFE_ARCHIVE"),
        ({"/absolute": b"x"}, "UNSAFE_ARCHIVE"),
        ({"C:/escape": b"x"}, "UNSAFE_ARCHIVE"),
        ({"word\\escape": b"x"}, "UNSAFE_ARCHIVE"),
        ({"WORD/DOCUMENT.XML": b"x"}, "UNSAFE_ARCHIVE"),
        ({"word/vbaProject.bin": b"x"}, "ACTIVE_CONTENT"),
        ({"word/embeddings/file.docx": b"x"}, "ACTIVE_CONTENT"),
        ({"bomb.txt": b"0" * 1024 * 1024}, "ARCHIVE_LIMIT"),
    ],
)
def test_U04_T07_hostile_archives(tmp_path, make_docx, extra, error):
    path = tmp_path / "file.docx"
    data = make_docx(extras=extra)
    if "word\\escape" in extra:
        data = data.replace(b"word/escape", b"word\\escape")
    path.write_bytes(data)
    assert docx(path, LIMITS)["error"] == error


def test_XML_entity_bomb_rejected(tmp_path, make_docx):
    path = tmp_path / "file.docx"
    path.write_bytes(make_docx(document=b'<!DOCTYPE doc [<!ENTITY x "secret">]><doc>&x;</doc>'))
    with pytest.raises(DefusedXmlException):
        docx(path, LIMITS)


def test_external_relationship_rejected(tmp_path, make_docx):
    path = tmp_path / "file.docx"
    path.write_bytes(
        make_docx(
            extras={
                "word/_rels/document.xml.rels": (
                    b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    b'<Relationship Type="image" TargetMode="External" '
                    b'Target="https://attacker.test/template"/></Relationships>'
                )
            }
        )
    )
    assert docx(path, LIMITS)["error"] == "EXTERNAL_RESOURCE"


@pytest.mark.parametrize("limits", [{**LIMITS, "entries": 2}, {**LIMITS, "expanded": 5}])
def test_archive_count_and_expansion_caps(tmp_path, make_docx, limits):
    path = tmp_path / "file.docx"
    path.write_bytes(make_docx())
    assert docx(path, limits)["error"] == "ARCHIVE_LIMIT"


def test_U04_T08_filename_is_display_only():
    assert filename("..%2F..%2FResume.PDF") == ("Resume.PDF", "pdf")
    assert filename(r"C:\private\Resume.docx") == ("Resume.docx", "docx")
    for name in ["", "program.exe", "%ff.pdf", "x" * 241 + ".pdf"]:
        with pytest.raises(UploadError):
            filename(name)


@pytest.mark.asyncio
async def test_storage_immutable_bounded_partial_cleanup(tmp_path):
    store = LocalStorage(tmp_path, 4)
    key = f"{uuid4().hex}/{uuid4().hex}.pdf"

    async def chunks():
        yield b"1234"

    await store.save(key, chunks())
    assert await store.exists(key) and await store.read(key) == b"1234"
    with pytest.raises(FileExistsError):
        await store.save(key, chunks())
    assert await store.read(key) == b"1234"
    await store.delete(key)
    await store.delete(key)
    assert not await store.exists(key)

    async def oversize():
        yield b"1234"
        yield b"5"

    with pytest.raises(ValueError):
        await store.save(key, oversize())
    assert not await store.exists(key)

    async def cancelled():
        yield b"1"
        raise asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        await store.save(key, cancelled())
    assert not await store.exists(key)


def test_storage_path_traversal_and_symlinks(tmp_path, monkeypatch):
    store = LocalStorage(tmp_path, 100)
    for key in ["../escape.pdf", "/absolute", r"C:\escape", "x/../file"]:
        with pytest.raises(ValueError):
            store.path(key)
    key = f"{uuid4().hex}/{uuid4().hex}.pdf"
    original = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda path: path == tmp_path or original(path))
    with pytest.raises(ValueError):
        store.path(key)


@pytest.mark.asyncio
async def test_real_bounded_worker(tmp_path, settings, make_pdf, make_docx):
    settings = settings.model_copy(update={"temp_storage_path": tmp_path})
    assert (await inspect_document(make_pdf(), "pdf", settings)).pages == 1
    assert (await inspect_document(make_docx(), "docx", settings)).pages is None
    assert list((tmp_path / ".inspect").iterdir()) == []
    with pytest.raises(UploadError):
        await inspect_document(b"%PDF-not-a-document", "pdf", settings)
    short = settings.model_copy(update={"document_inspection_timeout_seconds": 0.001})
    with pytest.raises(UploadError) as error:
        await inspect_document(make_pdf(), "pdf", short)
    assert error.value.status == 504


@pytest.mark.parametrize(
    "body",
    [
        "<w:altChunk/>",
        "<w:object/>",
        "<w:instrText>DDEAUTO unsafe</w:instrText>",
        '<w:fldSimple w:instr="INCLUDETEXT unsafe"/>',
    ],
)
def test_word_active_fields_and_embeds_rejected(tmp_path, make_docx, body):
    path = tmp_path / "file.docx"
    path.write_bytes(
        make_docx(
            document=f'<w:document xmlns:w="{W}"><w:body>{body}</w:body></w:document>'.encode()
        )
    )
    assert docx(path, LIMITS)["error"] == "ACTIVE_CONTENT"


@pytest.mark.parametrize(
    "target,external,kind,error",
    [
        ("../../escape.xml", False, "image", "UNSAFE_ARCHIVE"),
        ("file://secret", False, "image", "UNSAFE_ARCHIVE"),
        ("missing.xml", False, "image", "UNSAFE_ARCHIVE"),
        ("https://attacker.test", True, "attachedTemplate", "ACTIVE_CONTENT"),
        ("https://example.test", True, "hyperlink", None),
    ],
)
def test_relationship_boundaries(tmp_path, make_docx, target, external, kind, error):
    path = tmp_path / "file.docx"
    mode = 'TargetMode="External"' if external else ""
    rel = (
        f'<Relationships xmlns="{R}"><Relationship Type="http://example/{kind}" '
        f'Target="{target}" {mode}/></Relationships>'
    ).encode()
    path.write_bytes(make_docx(extras={"word/_rels/document.xml.rels": rel}))
    result = docx(path, LIMITS)
    assert result.get("error") == error


@pytest.mark.parametrize(
    "extra",
    [
        {"[Content_Types].xml": b"<bad/>"},
        {"_rels/.rels": b"<bad/>"},
        {"word/document.xml": b"<bad/>"},
        {"word/document.xml": f'<w:document xmlns:w="{W}"/>'.encode()},
        {"unknown.part": b"opaque"},
    ],
)
def test_incomplete_OPC_structures_rejected(tmp_path, make_docx, extra):
    path = tmp_path / "file.docx"
    path.write_bytes(make_docx(extras=extra))
    with pytest.raises(ValueError):
        docx(path, LIMITS)


def test_declared_and_manual_DOCX_pages_rejected(tmp_path, make_docx):
    path = tmp_path / "file.docx"
    for data in [
        make_docx(pages=11),
        make_docx(
            document=(
                f'<w:document xmlns:w="{W}"><w:body>'
                + ('<w:br w:type="page"/>' * 10)
                + "</w:body></w:document>"
            ).encode()
        ),
    ]:
        path.write_bytes(data)
        assert docx(path, LIMITS)["error"] == "INVALID_PAGES_OR_STRUCTURE"


def test_nested_PDF_Javascript_rejected(tmp_path):
    import pymupdf

    path = tmp_path / "file.pdf"
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((30, 50), "Synthetic")
        document.xref_set_key(page.xref, "A", "<</S /JavaScript /JS (app.alert(1))>>")
        document.save(path)
    assert pdf(path, LIMITS)["error"] == "ACTIVE_CONTENT"


def test_worker_entrypoint_safe_errors(tmp_path, make_pdf, make_docx, monkeypatch, capsys):
    import json
    import sys

    from app.uploads import worker

    monkeypatch.setattr(worker, "bound_memory", lambda: None)
    for kind, data in [("pdf", make_pdf()), ("docx", make_docx()), ("pdf", b"bad")]:
        path = tmp_path / f"file.{kind}"
        path.write_bytes(data)
        monkeypatch.setattr(sys, "argv", ["worker", str(path), kind, json.dumps(LIMITS)])
        worker.main()
        output = json.loads(capsys.readouterr().out)
        assert output.get("error") == ("CORRUPT_DOCUMENT" if data == b"bad" else None)

    def unavailable():
        raise OSError("private-resource-detail")

    monkeypatch.setattr(worker, "bound_memory", unavailable)
    worker.main()
    assert json.loads(capsys.readouterr().out) == {"error": "RESOURCE_LIMIT_UNAVAILABLE"}


def test_resource_limits_fail_closed_and_apply_caps(monkeypatch):
    import ctypes
    import sys
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    from app.uploads.limits import bound_memory

    monkeypatch.setattr(sys, "platform", "win32")
    kernel = MagicMock()
    kernel.CreateJobObjectW.return_value = 1
    kernel.SetInformationJobObject.return_value = 1
    kernel.AssignProcessToJobObject.return_value = 1
    monkeypatch.setattr(ctypes, "WinDLL", lambda *args, **kwargs: kernel, raising=False)
    bound_memory()
    kernel.SetInformationJobObject.return_value = 0
    with pytest.raises(RuntimeError):
        bound_memory()
    kernel.SetInformationJobObject.return_value = 1
    kernel.AssignProcessToJobObject.return_value = 0
    with pytest.raises(RuntimeError):
        bound_memory()
    monkeypatch.setattr(sys, "platform", "linux")
    resource = SimpleNamespace(RLIMIT_AS=9, setrlimit=MagicMock())
    monkeypatch.setitem(sys.modules, "resource", resource)
    bound_memory()
    resource.setrlimit.assert_called_once_with(9, (512 * 1024 * 1024, 512 * 1024 * 1024))


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["create", "write"])
async def test_inspection_temporary_write_failure_cleans_up(tmp_path, settings, monkeypatch, stage):
    from contextlib import contextmanager
    from types import SimpleNamespace

    from app.uploads import inspection

    original = inspection.tempfile.NamedTemporaryFile

    @contextmanager
    def broken(**kwargs):
        if stage == "create":
            raise OSError("private-temp-error")
        with original(**kwargs) as target:

            def failed_write(data):
                target.write(data[:3])
                raise OSError("private-temp-error")

            yield SimpleNamespace(name=target.name, write=failed_write)

    monkeypatch.setattr(inspection.tempfile, "NamedTemporaryFile", broken)
    settings = settings.model_copy(update={"temp_storage_path": tmp_path})
    with pytest.raises(OSError):
        await inspect_document(b"sample", "pdf", settings)
    assert list((tmp_path / ".inspect").iterdir()) == []
