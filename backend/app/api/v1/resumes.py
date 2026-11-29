import hashlib

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select

from app.core.responses import response
from app.db.models import Resume
from app.sessions.context import session_context
from app.uploads.errors import UploadError
from app.uploads.service import accept
from app.uploads.storage import StorageProvider

router = APIRouter(prefix="/resumes", tags=["resumes"])


def metadata(record: Resume) -> dict[str, object]:
    return {
        "id": str(record.id),
        "source_format": record.source_format,
        "upload": record.upload_metadata,
        "revision": record.revision,
        "parse_status": "pending" if record.original_cdm is None else "initialized",
    }


async def upload(request: Request) -> JSONResponse:
    for name in [
        "x-resume-filename",
        "content-type",
        "content-length",
        "x-expected-resume-id",
        "x-confirm-replacement",
    ]:
        if len(request.headers.getlist(name)) > 1:
            raise UploadError(400, "INVALID_INPUT", "Duplicate upload headers are not accepted.")
    if request.headers.get("content-encoding", "identity") != "identity":
        raise UploadError(
            415, "UNSUPPORTED_FILE_TYPE", "Content encodings are unsupported for resume uploads."
        )
    length = request.headers.get("content-length")
    if length is not None and (not length.isascii() or not length.isdigit()):
        raise UploadError(400, "INVALID_INPUT", "Content-Length must be a nonnegative integer.")
    storage: StorageProvider = request.app.state.storage
    try:
        record = await accept(
            session_context(request),
            request.app.state.database,
            storage,
            request.app.state.settings,
            request.stream(),
            request.headers.get("x-resume-filename", ""),
            request.headers.get("content-type", "").split(";", 1)[0].lower(),
            int(length) if length is not None else None,
            request.method == "PUT",
            request.headers.get("x-expected-resume-id"),
            request.headers.get("x-confirm-replacement") == "true",
        )
    except (OSError, ValueError):
        raise UploadError(
            503, "STORAGE_UNAVAILABLE", "Private file storage is unavailable. Retry the upload."
        ) from None
    return response(
        request,
        status=201 if request.method == "POST" else 200,
        data={
            "resume": metadata(record),
            "previous_file_cleanup_scheduled": request.method == "PUT",
        },
    )


router.add_api_route("/upload", upload, methods=["POST"])
router.add_api_route("/current", upload, methods=["PUT"])


async def current(request: Request) -> Resume:
    context = session_context(request)
    record = await context.transaction.scalar(
        select(Resume).where(Resume.session_id == context.record.id, Resume.is_active.is_(True))
    )
    if record is None:
        from fastapi import HTTPException

        raise HTTPException(404)
    return record


@router.get("/current")
async def get_current(request: Request) -> JSONResponse:
    return response(request, data={"resume": metadata(await current(request))})


@router.get("/current/original")
async def original(request: Request) -> Response:
    record = await current(request)
    storage: StorageProvider = request.app.state.storage
    try:
        content = await storage.read(record.storage_key)
        if hashlib.sha256(content).hexdigest() != record.upload_metadata.get("sha256"):
            raise ValueError
    except (OSError, ValueError):
        raise UploadError(
            503, "STORAGE_UNAVAILABLE", "Original file is temporarily unavailable."
        ) from None
    return Response(
        content,
        media_type=record.upload_metadata["mime_type"],
        headers={
            "Content-Disposition": f'attachment; filename="resume.{record.source_format}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )
