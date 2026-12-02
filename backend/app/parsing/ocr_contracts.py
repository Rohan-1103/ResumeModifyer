from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from app.cdm.models import BoundingBox, Document, Fraction, FrozenModel, PositiveInt, Text
from app.core.config import Settings
from app.parsing.contracts import ParseLimits, Reason

OCRReason = Literal[
    "OCR_DISABLED",
    "OCR_UNAVAILABLE",
    "OCR_TIMEOUT",
    "OCR_REVIEW_REQUIRED",
    "LOW_OCR_CONFIDENCE",
    "EMPTY_PAGE",
    "UNREADABLE_PAGE",
    "ORIENTATION_UNVERIFIED",
    "ROTATION_REVIEW_REQUIRED",
    "INVALID_OCR_OUTPUT",
]


class OCRLimits(ParseLimits):
    enabled: bool = True
    language: Literal["eng"] = "eng"
    tessdata_path: Path = Path("resources/tessdata")
    dpi: Annotated[int, Field(strict=True, ge=72, le=300)] = 200
    max_pixels: Annotated[int, Field(strict=True, ge=10_000, le=16_000_000)] = 8_000_000
    max_dimension: Annotated[int, Field(strict=True, ge=128, le=8192)] = 4096
    page_timeout_seconds: Annotated[float, Field(gt=0, le=60)] = 15.0
    native_min_confidence: Fraction = 0.8
    min_mean_confidence: Fraction = 0.85
    min_word_confidence: Fraction = 0.6
    max_words: Annotated[int, Field(strict=True, ge=1, le=10_000)] = 5000

    @classmethod
    def from_settings(cls, settings: Settings) -> Self:
        return cls(
            enabled=settings.ocr_enabled,
            language=settings.ocr_language,
            tessdata_path=settings.ocr_tessdata_path,
            dpi=settings.ocr_dpi,
            max_pixels=settings.ocr_max_pixels,
            max_dimension=settings.ocr_max_dimension,
            page_timeout_seconds=settings.ocr_page_timeout_seconds,
            min_mean_confidence=settings.ocr_min_mean_confidence,
            min_word_confidence=settings.ocr_min_word_confidence,
            max_bytes=settings.max_resume_file_size_mb * 1024 * 1024,
            max_pages=settings.max_resume_pages,
        )


class OCRWord(FrozenModel):
    text: Text
    bbox: BoundingBox
    confidence: Fraction
    block: PositiveInt
    paragraph: PositiveInt
    line: PositiveInt
    order: PositiveInt


class OCRPage(FrozenModel):
    page: PositiveInt
    status: Literal["native", "ocr", "low_confidence", "empty", "unreadable"]
    words: tuple[OCRWord, ...] = ()
    confidence: Fraction
    width_px: PositiveInt | None = None
    height_px: PositiveInt | None = None
    rotation_degrees: Literal[0, 90, 180, 270] = 0


class OCRResult(FrozenModel):
    status: Literal["parsed", "needs_review", "empty", "unsupported", "invalid", "rejected"]
    document: Document | None = None
    candidate: Document | None = None
    reasons: tuple[Reason | OCRReason, ...] = ()
    pages: tuple[OCRPage, ...] = ()

    @model_validator(mode="after")
    def review_boundary(self) -> Self:
        if self.status == "parsed":
            if (
                self.document is None
                or self.candidate is not None
                or any(p.status != "native" for p in self.pages)
            ):
                raise ValueError("Only native text can be exposed as a parsed document")
        elif self.document is not None:
            raise ValueError("Unverified OCR cannot be an original document")
        if (self.candidate is not None) != (self.status == "needs_review"):
            raise ValueError("OCR candidate requires review")
        if self.status != "parsed" and not self.reasons:
            raise ValueError("Non-success requires a reason")
        source = self.document or self.candidate
        if source is not None and (
            source.source_format != "pdf"
            or tuple(p.page for p in self.pages) != tuple(range(1, len(source.layout.pages) + 1))
        ):
            raise ValueError("Invalid OCR source/page binding")
        return self
