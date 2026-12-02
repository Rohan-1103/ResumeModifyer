"""Internal bytes-to-CDM boundary; no path supplied by a client is accepted."""

import asyncio
import os
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import ValidationError

from app.parsing.contracts import ParseLimits, PDFParseResult
from app.parsing.docx_contracts import DOCXLimits, DOCXParseResult
from app.parsing.ocr_contracts import OCRLimits, OCRResult

DEFAULT_LIMITS = ParseLimits()
MAX_RESULT_BYTES = 12 * 1024 * 1024
DEFAULT_DOCX_LIMITS = DOCXLimits()
DEFAULT_OCR_LIMITS = OCRLimits()


async def parse_pdf(
    content: bytes,
    document_id: UUID,
    temporary_root: Path,
    limits: ParseLimits = DEFAULT_LIMITS,
) -> PDFParseResult:
    return await _parse(content, document_id, temporary_root, limits, "pdf", PDFParseResult)


async def parse_docx(
    content: bytes,
    document_id: UUID,
    temporary_root: Path,
    limits: DOCXLimits = DEFAULT_DOCX_LIMITS,
) -> DOCXParseResult:
    return await _parse(content, document_id, temporary_root, limits, "docx", DOCXParseResult)


async def parse_pdf_with_ocr(
    content: bytes, document_id: UUID, temporary_root: Path, limits: OCRLimits = DEFAULT_OCR_LIMITS
) -> OCRResult:
    limits = limits.model_copy(update={"tessdata_path": limits.tessdata_path.resolve()})
    return await _parse(content, document_id, temporary_root, limits, "ocr", OCRResult)


async def _parse[ResultT: (PDFParseResult, DOCXParseResult, OCRResult)](
    content: bytes,
    document_id: UUID,
    temporary_root: Path,
    limits: ParseLimits,
    kind: Literal["pdf", "docx", "ocr"],
    result_type: type[ResultT],
) -> ResultT:
    """Caller must first authorize an owned immutable upload; no persistence is performed."""
    if len(content) > limits.max_bytes:
        return result_type(status="rejected", reasons=("FILE_LIMIT",))
    process = None
    try:
        temporary_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="parse-", dir=temporary_root) as directory:
            path = Path(directory) / ("source.pdf" if kind == "ocr" else f"source.{kind}")
            path.write_bytes(content)
            env = {
                key: value
                for key, value in os.environ.items()
                if key.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG"}
            }
            env.update(PATH=os.defpath, PYTHONIOENCODING="utf-8", OMP_THREAD_LIMIT="1")
            creationflags = 0
            if sys.platform == "win32":
                creationflags = subprocess.CREATE_NO_WINDOW
            try:
                async with asyncio.timeout(limits.timeout_seconds):
                    launch = asyncio.create_task(
                        asyncio.create_subprocess_exec(
                            sys.executable,
                            "-m",
                            "app.parsing.worker",
                            str(path.resolve()),
                            str(document_id),
                            limits.model_dump_json(),
                            kind,
                            cwd=Path(__file__).resolve().parents[2],
                            env=env,
                            stdout=asyncio.subprocess.PIPE,
                            stderr=asyncio.subprocess.DEVNULL,
                            creationflags=creationflags,
                        )
                    )
                    try:
                        process = await asyncio.shield(launch)
                    except asyncio.CancelledError:
                        # Cancellation can arrive after OS launch but before its handle is returned.
                        # Acquire that handle so the finally block still reaps the child.
                        process = await launch
                        raise
                    assert process.stdout is not None
                    chunks = []
                    size = 0
                    while chunk := await process.stdout.read(65536):
                        size += len(chunk)
                        if size > MAX_RESULT_BYTES:
                            return result_type(status="rejected", reasons=("RESOURCE_LIMIT",))
                        chunks.append(chunk)
                    await process.wait()
                    if process.returncode != 0:
                        return result_type(
                            status="invalid",
                            reasons=("INVALID_DOCX",) if kind == "docx" else ("INVALID_PDF",),
                        )
                    result = result_type.model_validate_json(b"".join(chunks))
                    document = (
                        result.candidate or result.document
                        if isinstance(result, OCRResult)
                        else result.document
                    )
                    if document and (
                        document.document_id != document_id
                        or document.source_format != ("pdf" if kind == "ocr" else kind)
                        or document.source_sha256 != sha256(content).hexdigest()
                        or document.revision != 1
                    ):
                        return result_type(
                            status="invalid",
                            reasons=("INVALID_DOCX",) if kind == "docx" else ("INVALID_PDF",),
                        )
                    return result
            finally:
                # Reap before deleting the private source, including timeout/cancellation/overflow.
                if process is not None and process.returncode is None:
                    process.kill()
                    await process.wait()
    except TimeoutError:
        return result_type(status="rejected", reasons=("PROCESSING_TIMEOUT",))
    except (ValueError, ValidationError):
        return result_type(
            status="invalid", reasons=("INVALID_DOCX",) if kind == "docx" else ("INVALID_PDF",)
        )
    except OSError:
        return result_type(status="rejected", reasons=("PARSER_UNAVAILABLE",))
