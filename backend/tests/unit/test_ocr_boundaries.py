from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.parsing import ocr, service, worker
from app.parsing.ocr_contracts import OCRLimits, OCRResult

pytestmark = pytest.mark.unit


def test_configuration_factory_no_secrets(settings):
    settings.ocr_enabled = False
    settings.ocr_dpi = 144
    limits = OCRLimits.from_settings(settings)
    assert not limits.enabled and limits.dpi == 144
    assert limits.max_pages == settings.max_resume_pages
    assert "database_url" not in limits.model_dump() and "groq_api_key" not in limits.model_dump()


@pytest.mark.parametrize(
    "field,value",
    [
        ("ocr_dpi", 301),
        ("ocr_max_pixels", 0),
        ("ocr_language", "../../secret"),
        ("ocr_min_mean_confidence", float("nan")),
        ("ocr_page_timeout_seconds", 0),
    ],
)
def test_invalid_ocr_settings(settings, field, value):
    from app.core.config import Settings

    with pytest.raises(ValueError):
        Settings(_env_file=None, database_url=settings.database_url, **{field: value})


def test_malformed_source_is_sanitized(tmp_path):
    path = tmp_path / "source.pdf"
    path.write_bytes(b"not-a-pdf")
    result = ocr.recover_pdf(path, uuid4())
    assert result.status == "invalid" and result.reasons == ("INVALID_PDF",)


def test_unsafe_and_encrypted_sources(tmp_path, make_pdf):
    path = tmp_path / "source.pdf"
    path.write_bytes(make_pdf(active=True))
    assert ocr.recover_pdf(path, uuid4()).reasons == ("UNSAFE_DOCUMENT",)
    path.write_bytes(make_pdf(encrypted=True))
    assert ocr.recover_pdf(path, uuid4()).reasons == ("ENCRYPTED_PDF",)


def test_ocr_worker_dispatch(tmp_path, scanned_pdf, monkeypatch, capsys):
    path = tmp_path / "source.pdf"
    path.write_bytes(scanned_pdf())
    limits = OCRLimits(enabled=False)
    monkeypatch.setattr(worker, "bound_memory", lambda: None)
    monkeypatch.setattr(
        worker.sys, "argv", ["worker", str(path), str(uuid4()), limits.model_dump_json(), "ocr"]
    )
    worker.main()
    result = OCRResult.model_validate_json(capsys.readouterr().out)
    assert result.reasons == ("OCR_DISABLED",)


@pytest.mark.asyncio
async def test_candidate_source_binding_and_nested_cleanup(tmp_path, scanned_pdf, monkeypatch):
    import json

    from test_ocr import word

    source, identity = scanned_pdf(), uuid4()
    path = tmp_path / "input.pdf"
    path.write_bytes(source)
    monkeypatch.setattr(ocr, "recognize", lambda *args: (word(),))
    result = ocr.recover_pdf(path, identity)
    path.unlink()
    payload = result.model_dump(mode="json")
    payload["candidate"]["source_sha256"] = "f" * 64
    stdout = SimpleNamespace(read=AsyncMock(side_effect=[json.dumps(payload).encode(), b""]))
    process = SimpleNamespace(stdout=stdout, returncode=0, wait=AsyncMock())

    async def spawn(*args, **kwargs):
        from pathlib import Path

        private = Path(args[3]).parent / "ocr-private"
        private.mkdir()
        (private / "page_1.png").write_bytes(b"synthetic-image")
        assert "GROQ_API_KEY" not in kwargs["env"] and "DATABASE_URL" not in kwargs["env"]
        return process

    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", spawn)
    actual = await service.parse_pdf_with_ocr(source, identity, tmp_path)
    assert actual.reasons == ("INVALID_PDF",)
    assert list(tmp_path.iterdir()) == []


def test_bad_result_page_binding(tmp_path, scanned_pdf, monkeypatch):
    from test_ocr import word

    path = tmp_path / "source.pdf"
    path.write_bytes(scanned_pdf())
    monkeypatch.setattr(ocr, "recognize", lambda *args: (word(),))
    result = ocr.recover_pdf(path, uuid4())
    with pytest.raises(ValueError):
        result.model_copy(update={"pages": ()})
