"""Stable public API envelopes."""

from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse


def response(
    request: Request,
    *,
    data: dict[str, Any] | None = None,
    status: int = 200,
    code: str | None = None,
    message: str | None = None,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        headers={"Cache-Control": "no-store"},
        content={
            "success": code is None,
            "data": data if code is None else None,
            "error": None
            if code is None
            else {"code": code, "message": message, "details": details},
            "meta": {"request_id": request.state.request_id, "document_revision": None},
        },
    )
