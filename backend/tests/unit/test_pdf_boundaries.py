import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.parsing import service, worker
from app.parsing.contracts import ParseLimits, PDFParseResult

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "outcome", ["bad_json", "exit", "overflow", "missing", "wrong_id", "valid"]
)
async def test_service_bounded_untrusted_output(outcome, monkeypatch, tmp_path, make_pdf):
    content, identity = make_pdf(), uuid4()
    if outcome in {"wrong_id", "valid"}:
        from app.parsing.pdf import extract_pdf

        raw = (
            extract_pdf(content, uuid4() if outcome == "wrong_id" else identity)
            .model_dump_json()
            .encode()
        )
    else:
        raw = b"not-json"
    stdout = SimpleNamespace(read=AsyncMock(side_effect=[raw, b""]))
    process = SimpleNamespace(stdout=stdout, returncode=None, kill=lambda: None)

    async def wait():
        process.returncode = 1 if outcome == "exit" else 0

    process.wait = wait

    async def spawn(*args, **kwargs):
        assert "GROQ_API_KEY" not in kwargs["env"] and "DATABASE_URL" not in kwargs["env"]
        assert kwargs["stderr"] == asyncio.subprocess.DEVNULL
        if outcome == "missing":
            raise OSError("private system detail")
        return process

    monkeypatch.setenv("GROQ_API_KEY", "synthetic-never-inherited")
    monkeypatch.setenv("DATABASE_URL", "synthetic-never-inherited")
    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", spawn)
    if outcome == "overflow":
        monkeypatch.setattr(service, "MAX_RESULT_BYTES", 1)
    result = await service.parse_pdf(content, identity, tmp_path)
    expected = {"missing": "PARSER_UNAVAILABLE", "overflow": "RESOURCE_LIMIT"}
    if outcome == "valid":
        assert result.status == "parsed"
    else:
        assert result.reasons == (expected.get(outcome, "INVALID_PDF"),)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
async def test_service_rejects_size_before_spawning(tmp_path):
    result = await service.parse_pdf(b"too long", uuid4(), tmp_path, ParseLimits(max_bytes=1))
    assert result.reasons == ("FILE_LIMIT",) and list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
async def test_cancellation_during_launch_reaps_child(monkeypatch, tmp_path, make_pdf):
    starting, release = asyncio.Event(), asyncio.Event()
    process = SimpleNamespace(returncode=None, kill=lambda: None)

    async def wait():
        process.returncode = -1

    process.wait = wait

    async def spawn(*args, **kwargs):
        starting.set()
        await release.wait()
        return process

    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", spawn)
    task = asyncio.create_task(service.parse_pdf(make_pdf(), uuid4(), tmp_path))
    await starting.wait()
    task.cancel()
    await asyncio.sleep(0)
    assert not task.done()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert process.returncode == -1 and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "error,reason",
    [
        ("ENCRYPTED", "ENCRYPTED_PDF"),
        ("ACTIVE_CONTENT", "UNSAFE_DOCUMENT"),
        ("UNKNOWN_ERROR", "INVALID_PDF"),
    ],
)
def test_worker_inspection_contract(tmp_path, make_pdf, monkeypatch, error, reason):
    path = tmp_path / "source.pdf"
    path.write_bytes(make_pdf())
    monkeypatch.setattr(worker, "inspect_pdf", lambda *args: {"error": error})
    assert worker.run(path, uuid4(), ParseLimits()).reasons == (reason,)


def test_worker_size_limit(tmp_path):
    path = tmp_path / "source.pdf"
    path.write_bytes(b"large")
    assert worker.run(path, uuid4(), ParseLimits(max_bytes=1)).reasons == ("FILE_LIMIT",)


@pytest.mark.parametrize("case", ["memory", "bad_args", "valid"])
def test_worker_main_sanitized(monkeypatch, capsys, tmp_path, make_pdf, case):
    path = tmp_path / "source.pdf"
    path.write_bytes(make_pdf())

    def cap():
        if case == "memory":
            raise RuntimeError("secret")

    monkeypatch.setattr(worker, "bound_memory", cap)
    monkeypatch.setattr(
        worker.sys,
        "argv",
        ["worker", str(path), str(uuid4()), "{}"] if case != "bad_args" else ["worker"],
    )
    worker.main()
    captured = capsys.readouterr()
    result = PDFParseResult.model_validate_json(captured.out)
    assert "secret" not in captured.out and not captured.err
    assert result.status == (
        "parsed" if case == "valid" else "rejected" if case == "memory" else "invalid"
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "parsed"},
        {"status": "invalid"},
        {"status": "ocr_required"},
    ],
)
def test_result_consistency(payload):
    with pytest.raises(ValueError):
        PDFParseResult.model_validate(payload)
