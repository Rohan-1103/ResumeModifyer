import asyncio
from uuid import uuid4

import pytest

from app.parsing.contracts import ParseLimits
from app.parsing.service import parse_pdf

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_real_bounded_parser_and_cleanup(tmp_path, make_pdf):
    identity = uuid4()
    content = make_pdf(pages=2)
    result = await parse_pdf(content, identity, tmp_path)
    assert result.status == "parsed" and result.document.document_id == identity
    assert len(result.document.layout.pages) == 2
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "options,status,reason",
    [
        ({"active": True}, "rejected", "UNSAFE_DOCUMENT"),
        ({"encrypted": True}, "invalid", "ENCRYPTED_PDF"),
        ({"blank": True}, "ocr_required", "OCR_REQUIRED"),
        ({"pages": 11}, "rejected", "PAGE_LIMIT"),
    ],
)
async def test_real_worker_security(options, status, reason, tmp_path, make_pdf):
    result = await parse_pdf(make_pdf(**options), uuid4(), tmp_path)
    assert result.status == status and reason in result.reasons
    assert result.document is None and list(tmp_path.iterdir()) == []


async def test_real_timeout_reaps_process(tmp_path, make_pdf):
    result = await parse_pdf(make_pdf(), uuid4(), tmp_path, ParseLimits(timeout_seconds=0.001))
    assert result.reasons == ("PROCESSING_TIMEOUT",)
    assert list(tmp_path.iterdir()) == []


async def test_real_cancellation_reaps_process(tmp_path, make_pdf, monkeypatch):
    from app.parsing import service

    started = asyncio.Event()
    original = asyncio.create_subprocess_exec
    processes = []

    async def spawn(*args, **kwargs):
        process = await original(*args, **kwargs)
        processes.append(process)
        started.set()
        return process

    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", spawn)
    task = asyncio.create_task(parse_pdf(make_pdf(), uuid4(), tmp_path))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert processes[0].returncode is not None
    assert list(tmp_path.iterdir()) == []
