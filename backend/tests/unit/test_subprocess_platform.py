import importlib
import json
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

pytestmark = [pytest.mark.unit, pytest.mark.asyncio]


@pytest.mark.parametrize("module_name", ["app.uploads.inspection", "app.parsing.service"])
@pytest.mark.parametrize("platform", ["linux", "win32"])
async def test_worker_creation_flags_are_platform_safe(
    module_name, platform, monkeypatch, tmp_path, settings
):
    module = importlib.import_module(module_name)
    hidden_window_flag = 0x08000000
    monkeypatch.setattr(
        module, "sys", SimpleNamespace(platform=platform, executable=sys.executable)
    )
    # On POSIX the attribute does not exist, rather than merely having a zero value.
    monkeypatch.setattr(
        module,
        "subprocess",
        SimpleNamespace(CREATE_NO_WINDOW=hidden_window_flag)
        if platform == "win32"
        else SimpleNamespace(),
    )
    inspection = module_name == "app.uploads.inspection"
    raw = json.dumps(
        {"pages": 1, "declared_pages": None, "warnings": ["LAYOUT_REVIEW_REQUIRED"]}
        if inspection
        else {"status": "invalid", "reasons": ["INVALID_PDF"]}
    ).encode()
    process = SimpleNamespace(
        stdout=SimpleNamespace(
            read=AsyncMock(side_effect=[raw, b""]), readline=AsyncMock(return_value=raw)
        ),
        returncode=0,
        wait=AsyncMock(),
    )

    async def spawn(*args, **kwargs):
        assert kwargs["creationflags"] == (hidden_window_flag if platform == "win32" else 0)
        return process

    monkeypatch.setattr(module.asyncio, "create_subprocess_exec", spawn)
    if inspection:
        result = await module.inspect_document(
            b"synthetic", "pdf", settings.model_copy(update={"temp_storage_path": tmp_path})
        )
        assert result.pages == 1
        assert list((tmp_path / ".inspect").iterdir()) == []
    else:
        result = await module.parse_pdf(b"synthetic", uuid4(), tmp_path)
        assert result.reasons == ("INVALID_PDF",)
        assert list(tmp_path.iterdir()) == []
