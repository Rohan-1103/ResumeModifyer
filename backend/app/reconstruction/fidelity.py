"""Compare actual rendered PDF with immutable PDF source, using U00's measured gates."""

import hashlib
import re
from collections import defaultdict
from math import ceil
from typing import Any

import pymupdf

from app.cdm.models import Document, FrozenModel
from app.reconstruction.contracts import Reconstruction, RenderedDocument
from app.reconstruction.html import logical_text
from app.reconstruction.service import ReconstructionError, validate_layout


class PageComparison(FrozenModel):
    page_number: int
    width_error_pt: float
    height_error_pt: float
    source_drawings: int
    output_drawings: int
    raster_mean_difference: float
    raster_changed_fraction: float


class FidelityReport(FrozenModel):
    passed: bool
    document_digest: str
    reasons: tuple[str, ...]
    logical_text_equal: bool
    page_count_equal: bool
    max_displacement_pt: float | None
    max_font_delta_pt: float | None
    tolerance_pt: float
    pages: tuple[PageComparison, ...]
    # Automatic geometry/text checks never stand in for visual or user approval.
    visual_review_required: bool = True


def normalized(texts: tuple[str, ...]) -> str:
    return " ".join(re.sub(r"(?:[ \t]*[\r\n]+[ \t]*)+", " ", text.strip()) for text in texts)


def spans(page: Any) -> list[dict[str, Any]]:
    return [
        s
        for group in page.get_text("dict")["blocks"]
        for line in group.get("lines", [])
        for s in line["spans"]
        if s["text"].strip()
    ]


def compare_pdf(
    document: Document,
    layout: Reconstruction,
    rendered: RenderedDocument,
    source: bytes,
) -> FidelityReport:
    validate_layout(document, layout)
    if (
        layout.status == "blocked"
        or document.source_format != "pdf"
        or hashlib.sha256(source).hexdigest() != document.source_sha256
        or rendered.document_digest != layout.document_digest
    ):
        raise ReconstructionError("FIDELITY_SOURCE_MISMATCH")
    if len(source) > 10_000_000 or len(rendered.pdf) > 10_000_000:
        raise ReconstructionError("RECONSTRUCTION_LIMIT")
    reasons: set[str] = set()
    metrics: list[PageComparison] = []
    displacement: list[float] = []
    font_delta: list[float] = []
    tolerance = (
        4.0
        if len(layout.pages) > 1 or any(len(p.metadata.columns) > 1 for p in layout.pages)
        else 3.0
    )
    try:
        with (
            pymupdf.open(stream=source, filetype="pdf") as original,  # type: ignore[no-untyped-call]
            pymupdf.open(stream=rendered.pdf, filetype="pdf") as output,  # type: ignore[no-untyped-call]
        ):
            if len(original) > 100 or len(output) > 100:
                raise ReconstructionError("RECONSTRUCTION_LIMIT")
            pages_equal = len(original) == len(output) == len(layout.pages)
            expected = normalized(
                tuple(t for s in document.sections for t in logical_text(s.blocks))
            )
            text_equal = (
                expected
                == normalized(tuple(p.get_text(sort=False) for p in original))
                == normalized(tuple(p.get_text(sort=False) for p in output))
            )
            if not pages_equal:
                reasons.add("PAGE_COUNT_MISMATCH")
            if not text_equal:
                reasons.add("TEXT_MISMATCH")
            for i in range(min(len(original), len(output))):
                before, after = original[i], output[i]
                actual = spans(after)
                if len(actual) > 3000 or len(spans(before)) > 3000:
                    raise ReconstructionError("RECONSTRUCTION_LIMIT")
                occurrences: dict[str, int] = defaultdict(int)
                for span in spans(before):
                    text = span["text"].strip()
                    matches = [s for s in actual if s["text"].strip() == text]
                    nth = occurrences[text]
                    occurrences[text] += 1
                    if nth >= len(matches):
                        reasons.add("SPAN_MISMATCH")
                        continue
                    other = matches[nth]
                    displacement.append(
                        max(abs(span["bbox"][j] - other["bbox"][j]) for j in (0, 1))
                    )
                    font_delta.append(abs(span["size"] - other["size"]))
                words = after.get_text("words")
                if len(words) > 3000:
                    raise ReconstructionError("RECONSTRUCTION_LIMIT")
                for j, word in enumerate(words):
                    if not (after.rect + (-0.5, -0.5, 0.5, 0.5)).contains(
                        pymupdf.Rect(word[:4])  # type: ignore[no-untyped-call]
                    ):
                        reasons.add("CLIPPED_TEXT")
                    for other_word in words[j + 1 :]:
                        overlap = pymupdf.Rect(word[:4]) & pymupdf.Rect(other_word[:4])  # type: ignore[no-untyped-call]
                        if overlap.width > 1 and overlap.height > 1:
                            reasons.add("OVERLAPPING_TEXT")
                # Raster statistics supplement geometry; no universal pixel threshold is claimed.
                raster_width = max(ceil(before.rect.width * 2), ceil(after.rect.width * 2))
                raster_height = max(ceil(before.rect.height * 2), ceil(after.rect.height * 2))
                if raster_width * raster_height > 6_000_000:
                    raise ReconstructionError("RECONSTRUCTION_LIMIT")
                a = before.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)  # type: ignore[no-untyped-call]
                b = after.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)  # type: ignore[no-untyped-call]
                if a.width * a.height > 6_000_000 or b.width * b.height > 6_000_000:
                    raise ReconstructionError("RECONSTRUCTION_LIMIT")
                width, height = max(a.width, b.width), max(a.height, b.height)
                canvas_a = bytearray(b"\xff") * (width * height * 3)
                canvas_b = bytearray(canvas_a)
                for pix, canvas in ((a, canvas_a), (b, canvas_b)):
                    samples = pix.samples
                    for row in range(pix.height):
                        canvas[row * width * 3 : row * width * 3 + pix.width * 3] = samples[
                            row * pix.stride : row * pix.stride + pix.width * 3
                        ]
                total = changed = 0
                for x, y in zip(canvas_a, canvas_b, strict=True):
                    difference = abs(x - y)
                    total += difference
                    changed += difference > 10
                metric = PageComparison(
                    page_number=i + 1,
                    width_error_pt=abs(before.rect.width - after.rect.width),
                    height_error_pt=abs(before.rect.height - after.rect.height),
                    source_drawings=len(before.get_drawings()),
                    output_drawings=len(after.get_drawings()),
                    raster_mean_difference=total / len(canvas_a),
                    raster_changed_fraction=changed / len(canvas_a),
                )
                metrics.append(metric)
                if metric.width_error_pt > 1 or metric.height_error_pt > 1:
                    reasons.add("PAGE_SIZE_MISMATCH")
                if metric.source_drawings != metric.output_drawings:
                    reasons.add("DRAWINGS_MISMATCH")
    except ReconstructionError:
        raise
    except Exception:
        raise ReconstructionError("FIDELITY_INVALID_PDF") from None
    maximum = max(displacement, default=None)
    font_maximum = max(font_delta, default=None)
    if maximum is None or maximum > tolerance:
        reasons.add("GEOMETRY_MISMATCH")
    if font_maximum is None or font_maximum > 0.5:
        reasons.add("FONT_MISMATCH")
    return FidelityReport(
        passed=not reasons,
        document_digest=layout.document_digest,
        reasons=tuple(sorted(reasons)),
        logical_text_equal=text_equal,
        page_count_equal=pages_equal,
        max_displacement_pt=maximum,
        max_font_delta_pt=font_maximum,
        tolerance_pt=tolerance,
        pages=tuple(metrics),
    )
