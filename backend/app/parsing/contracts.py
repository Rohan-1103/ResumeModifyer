from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from app.cdm.models import Document, Fraction, FrozenModel

Reason = Literal[
    "INVALID_PDF",
    "ENCRYPTED_PDF",
    "PAGE_LIMIT",
    "FILE_LIMIT",
    "RESOURCE_LIMIT",
    "PROCESSING_TIMEOUT",
    "PARSER_UNAVAILABLE",
    "UNSAFE_DOCUMENT",
    "OCR_REQUIRED",
    "HIDDEN_TEXT",
    "FONT_ENCODING",
    "AMBIGUOUS_READING_ORDER",
    "UNSUPPORTED_TABLE",
    "UNSUPPORTED_GRAPHICS",
    "UNSUPPORTED_IMAGE",
    "UNSAFE_LINK",
    "UNSUPPORTED_LAYOUT",
]


class ParseLimits(FrozenModel):
    max_bytes: Annotated[int, Field(strict=True, ge=1, le=100 * 1024 * 1024)] = 10 * 1024 * 1024
    max_pages: Annotated[int, Field(strict=True, ge=1, le=100)] = 10
    max_characters: Annotated[int, Field(strict=True, ge=1, le=1_000_000)] = 100_000
    max_lines: Annotated[int, Field(strict=True, ge=1, le=10_000)] = 1000
    timeout_seconds: Annotated[float, Field(gt=0, le=120)] = 30.0


class PageMetrics(FrozenModel):
    page: int
    characters: int
    suspect_characters: int
    images: int
    drawings: int
    confidence: Fraction


class PDFParseResult(FrozenModel):
    status: Literal["parsed", "needs_review", "ocr_required", "invalid", "rejected"]
    document: Document | None = None
    reasons: tuple[Reason, ...] = ()
    pages: tuple[PageMetrics, ...] = ()

    @model_validator(mode="after")
    def outcome(self) -> Self:
        if (self.document is not None) != (self.status in {"parsed", "needs_review"}):
            raise ValueError("Parse status and document disagree")
        if self.status != "parsed" and not self.reasons:
            raise ValueError("Non-success result requires a reason")
        return self
