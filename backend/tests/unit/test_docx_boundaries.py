from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.parsing import service, worker
from app.parsing.docx import extract_docx
from app.parsing.docx_contracts import DOCXLimits, DOCXParseResult

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
@pytest.mark.parametrize("mismatch", ["document_id", "source_sha256", "revision"])
async def test_service_rejects_wrong_source(native_docx, tmp_path, monkeypatch, mismatch):
    source, identity = native_docx(), uuid4()
    payload = extract_docx(source, identity).model_dump(mode="json")
    payload["document"][mismatch] = {
        "document_id": str(uuid4()),
        "source_sha256": "f" * 64,
        "revision": 2,
    }[mismatch]
    import json

    stdout = SimpleNamespace(read=AsyncMock(side_effect=[json.dumps(payload).encode(), b""]))
    process = SimpleNamespace(stdout=stdout, returncode=0, wait=AsyncMock())
    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", AsyncMock(return_value=process))
    result = await service.parse_docx(source, identity, tmp_path)
    assert result.status == "invalid" and result.reasons == ("INVALID_DOCX",)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("case", ["valid", "size", "malformed", "memory"])
def test_docx_worker_main(native_docx, tmp_path, monkeypatch, capsys, case):
    path = tmp_path / "source.docx"
    path.write_bytes(b"broken" if case == "malformed" else native_docx())

    def cap():
        if case == "memory":
            raise OSError("private system information")

    monkeypatch.setattr(worker, "bound_memory", cap)
    limits = DOCXLimits(max_bytes=1) if case == "size" else DOCXLimits()
    monkeypatch.setattr(
        worker.sys, "argv", ["worker", str(path), str(uuid4()), limits.model_dump_json(), "docx"]
    )
    worker.main()
    captured = capsys.readouterr()
    result = DOCXParseResult.model_validate_json(captured.out)
    assert "private system" not in captured.out
    assert (
        result.status
        == {"valid": "parsed", "size": "rejected", "memory": "rejected", "malformed": "invalid"}[
            case
        ]
    )


@pytest.mark.parametrize("case", ["layout", "sequence", "section", "story", "numbering"])
def test_result_metadata_references_are_validated(native_docx, case):
    source = native_docx(lambda d: d.add_paragraph("Item", style="List Number"))
    payload = extract_docx(source, uuid4()).model_dump(mode="json")
    native = payload["native_sections"][0]
    if case == "layout":
        payload["native_sections"] = []
    elif case == "sequence":
        native["layout_index"] = 1
    elif case == "section":
        native["section_id"] = "missing"
    elif case == "story":
        native["stories"] = [
            {
                "kind": "header",
                "variant": "default",
                "section_id": "missing",
                "inherited": False,
                "enabled": True,
            }
        ]
    else:
        payload["numbering"][0]["block_id"] = "missing"
    with pytest.raises(ValueError):
        DOCXParseResult.model_validate(payload)
