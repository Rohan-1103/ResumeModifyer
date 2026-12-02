import asyncio
from pathlib import Path
from uuid import uuid4

import pytest

from app.cdm.models import ListBlock, Paragraph, Table
from app.parsing.docx import extract_docx
from app.parsing.docx_contracts import DOCXLimits
from app.parsing.service import parse_docx

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_real_docx_worker(native_docx, tmp_path):
    identity = uuid4()
    source = native_docx()
    result = await parse_docx(source, identity, tmp_path)
    assert result.status == "parsed" and result.document.document_id == identity
    assert result.document.source_format == "docx"
    assert list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
async def test_real_docx_timeout_and_invalid(native_docx, tmp_path):
    result = await parse_docx(native_docx(), uuid4(), tmp_path, DOCXLimits(timeout_seconds=0.001))
    assert result.reasons == ("PROCESSING_TIMEOUT",)
    result = await parse_docx(b"malformed", uuid4(), tmp_path)
    assert result.reasons == ("INVALID_DOCX",) and list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
async def test_real_docx_cancel_during_processing(native_docx, tmp_path, monkeypatch):
    from app.parsing import service

    original = asyncio.create_subprocess_exec
    started, processes = asyncio.Event(), []

    async def spawn(*args, **kwargs):
        process = await original(*args, **kwargs)
        processes.append(process)
        started.set()
        return process

    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", spawn)
    task = asyncio.create_task(parse_docx(native_docx(), uuid4(), tmp_path))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert processes[0].returncode is not None and list(tmp_path.iterdir()) == []


FIXTURES = Path(__file__).resolve().parents[3] / "experiments/document_feasibility/fixtures"


@pytest.mark.parametrize(
    "name", ["table_01", "table_02", "table_03", "multi_docx_01", "multi_docx_02"]
)
def test_independent_U00_docx_fixtures(name):
    import json

    expected = next(
        f for f in json.loads((FIXTURES / "manifest.json").read_text()) if f["id"] == name
    )
    source = (FIXTURES / expected["path"]).read_bytes()
    result = extract_docx(source, uuid4())
    assert result.document, result.reasons

    def walk(blocks):
        for block in blocks:
            if isinstance(block, Paragraph) and block.text:
                yield block.text
            elif isinstance(block, Table):
                for row in block.rows:
                    for cell in row.cells:
                        yield from walk(cell.blocks)
            elif isinstance(block, ListBlock):
                for item in block.items:
                    yield from walk(item.blocks)

    actual = [text for section in result.document.sections for text in walk(section.blocks)]
    assert actual == expected["expected"]["expected_text"]
    assert source == (FIXTURES / expected["path"]).read_bytes()
