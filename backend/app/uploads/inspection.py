import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import Settings
from app.uploads.errors import UploadError, invalid


class Inspection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    pages: int | None = Field(ge=1, le=100)
    declared_pages: int | None = Field(ge=1, le=100)
    warnings: list[Literal["LAYOUT_REVIEW_REQUIRED", "DOCX_PAGE_COUNT_UNVERIFIED", "OCR_REQUIRED"]]


async def inspect_document(content: bytes, kind: str, settings: Settings) -> Inspection:
    directory = settings.temp_storage_path / ".inspect"
    await asyncio.to_thread(directory.mkdir, mode=0o700, parents=True, exist_ok=True)
    path: Path | None = None
    process: asyncio.subprocess.Process | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=directory, suffix=f".{kind}", delete=False) as file:
            path = Path(file.name)
            file.write(content)
        limits = {
            "pages": settings.max_resume_pages,
            "expanded": settings.max_docx_expanded_size_mb * 1024 * 1024,
            "entries": settings.max_docx_entries,
            "ratio": settings.max_docx_compression_ratio,
        }
        env = {
            key: value
            for key, value in os.environ.items()
            if key.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG"}
        }
        env["PATH"] = os.defpath
        env["PYTHONIOENCODING"] = "utf-8"
        creationflags = 0
        if sys.platform == "win32":
            creationflags = subprocess.CREATE_NO_WINDOW
        async with asyncio.timeout(settings.document_inspection_timeout_seconds):
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "app.uploads.worker",
                str(path.resolve()),
                kind,
                json.dumps(limits),
                cwd=Path(__file__).resolve().parents[2],
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                limit=8192,
                creationflags=creationflags,
            )
            assert process.stdout is not None
            raw = await process.stdout.readline()
            await process.wait()
            if process.returncode != 0:
                raise invalid()
        result = json.loads(raw)
        error = result.get("error")
        if error == "RESOURCE_LIMIT_UNAVAILABLE":
            raise UploadError(
                503, "INSPECTION_UNAVAILABLE", "Secure document inspection is unavailable."
            )
        if error == "SCANNED_PDF":
            if settings.ocr_enabled:
                return Inspection(
                    pages=result["pages"],
                    declared_pages=None,
                    warnings=["LAYOUT_REVIEW_REQUIRED", "OCR_REQUIRED"],
                )
            raise UploadError(
                415,
                "UNSUPPORTED_FILE_TYPE",
                "OCR is disabled. Enable OCR or upload a text PDF or DOCX.",
            )
        if error in {"ACTIVE_CONTENT", "EXTERNAL_RESOURCE", "UNSAFE_ARCHIVE", "ARCHIVE_LIMIT"}:
            raise invalid("Document contains unsafe active content or exceeds safe archive limits.")
        if error == "ENCRYPTED":
            raise invalid(
                "Password-protected documents are unsupported. Upload an unencrypted copy."
            )
        if error == "INVALID_PAGES_OR_STRUCTURE":
            raise invalid("Document has invalid structure or exceeds the configured page limit.")
        if error:
            raise invalid()
        return Inspection.model_validate(result)
    except TimeoutError:
        raise UploadError(504, "PROCESSING_TIMEOUT", "Document inspection timed out.") from None
    except (ValueError, TypeError):
        raise invalid() from None
    finally:
        if process is not None and process.returncode is None:
            process.kill()
            await process.wait()
        if path is not None:
            await asyncio.to_thread(path.unlink, missing_ok=True)
