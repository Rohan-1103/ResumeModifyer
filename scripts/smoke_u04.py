"""Native HTTP upload check using only existing synthetic U00 fixtures; no bearer artifacts."""

import hashlib
import json
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "specs/units/U04-file-upload/artifacts"


def main() -> None:
    client = build_opener(HTTPCookieProcessor(CookieJar()))

    def call(
        method: str, path: str, data: bytes | None = None, extra: dict[str, str] | None = None
    ) -> tuple[int, bytes]:
        headers = {"X-Resume-Client": "web", **(extra or {})}
        request = Request(
            "http://127.0.0.1:8000/api/v1" + path, method=method, data=data, headers=headers
        )
        try:
            with client.open(request, timeout=30) as result:
                return result.status, result.read()
        except HTTPError as result:
            return result.code, result.read()

    assert call("POST", "/sessions", b"")[0] == 201
    pdf = (ROOT / "experiments/document_feasibility/fixtures/single_01.pdf").read_bytes()
    docx = (ROOT / "experiments/document_feasibility/fixtures/table_01.docx").read_bytes()
    headers = {"Content-Type": "application/pdf", "X-Resume-Filename": "..%2Fresume.pdf"}
    status, body = call("POST", "/resumes/upload", pdf, headers)
    assert status == 201, body.decode()
    resume = json.loads(body)["data"]["resume"]
    assert resume["upload"]["sha256"] == hashlib.sha256(pdf).hexdigest()
    assert call("GET", "/resumes/current/original")[1] == pdf
    replacement = {**headers, "X-Expected-Resume-ID": resume["id"]}
    assert call("PUT", "/resumes/current", b"invalid", replacement)[0] == 422
    assert call("GET", "/resumes/current/original")[1] == pdf
    replacement.update(
        {
            "Content-Type": (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            ),
            "X-Resume-Filename": "resume.docx",
        }
    )
    status, body = call("PUT", "/resumes/current", docx, replacement)
    assert status == 200, body.decode()
    assert "DOCX_PAGE_COUNT_UNVERIFIED" in json.loads(body)["data"]["resume"]["upload"]["warnings"]
    assert call("GET", "/resumes/current/original")[1] == docx
    assert call("DELETE", "/sessions/me")[0] == 200
    assert call("GET", "/resumes/current/original")[0] == 401
    evidence = {
        "native_HTTP": "passed",
        "fixtures": ["single_01.pdf", "table_01.docx"],
        "PDF_upload_original_digest": True,
        "failed_replacement_preserves_original": True,
        "DOCX_replacement_original_digest": True,
        "DOCX_warning": True,
        "session_reset_invalidates_file_access": True,
    }
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    (ARTIFACTS / "http-smoke.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    print("PASS: native HTTP PDF/DOCX upload, exact originals, replacement failure and reset")


if __name__ == "__main__":
    main()
