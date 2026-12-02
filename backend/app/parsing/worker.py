"""Disposable parser entry point. stdout is a bounded private result, never a log."""

import sys
from pathlib import Path
from uuid import UUID

from app.parsing.contracts import ParseLimits, PDFParseResult
from app.parsing.docx_contracts import DOCXLimits, DOCXParseResult
from app.parsing.ocr_contracts import OCRLimits, OCRResult
from app.uploads.limits import bound_memory
from app.uploads.worker import pdf as inspect_pdf


def run(path: Path, identity: UUID, limits: ParseLimits) -> PDFParseResult:
    if path.stat().st_size > limits.max_bytes:
        return PDFParseResult(status="rejected", reasons=("FILE_LIMIT",))
    inspection = inspect_pdf(path, {"pages": limits.max_pages})
    error = inspection.get("error")
    if error == "ENCRYPTED":
        return PDFParseResult(status="invalid", reasons=("ENCRYPTED_PDF",))
    if error == "ACTIVE_CONTENT":
        return PDFParseResult(status="rejected", reasons=("UNSAFE_DOCUMENT",))
    if error not in {None, "SCANNED_PDF", "INVALID_PAGES_OR_STRUCTURE"}:
        return PDFParseResult(status="invalid", reasons=("INVALID_PDF",))
    from app.parsing.pdf import extract_pdf

    return extract_pdf(path.read_bytes(), identity, limits)


def main() -> None:
    kind = sys.argv[4] if len(sys.argv) > 4 else "pdf"
    result_type = (
        OCRResult if kind == "ocr" else DOCXParseResult if kind == "docx" else PDFParseResult
    )
    result: PDFParseResult | DOCXParseResult | OCRResult
    try:
        bound_memory()
    except Exception:
        result = result_type(status="rejected", reasons=("PARSER_UNAVAILABLE",))
    else:
        try:
            if kind == "ocr":
                from app.parsing.ocr import recover_pdf

                result = recover_pdf(
                    Path(sys.argv[1]), UUID(sys.argv[2]), OCRLimits.model_validate_json(sys.argv[3])
                )
            elif kind == "docx":
                from app.parsing.docx import extract_docx

                path = Path(sys.argv[1])
                limits = DOCXLimits.model_validate_json(sys.argv[3])
                result = (
                    DOCXParseResult(status="rejected", reasons=("FILE_LIMIT",))
                    if path.stat().st_size > limits.max_bytes
                    else extract_docx(path.read_bytes(), UUID(sys.argv[2]), limits)
                )
            elif kind == "pdf":
                result = run(
                    Path(sys.argv[1]),
                    UUID(sys.argv[2]),
                    ParseLimits.model_validate_json(sys.argv[3]),
                )
            else:
                result = PDFParseResult(status="invalid", reasons=("INVALID_PDF",))
        except Exception:
            result = result_type(
                status="invalid", reasons=("INVALID_DOCX",) if kind == "docx" else ("INVALID_PDF",)
            )
    print(result.model_dump_json())


if __name__ == "__main__":
    main()
