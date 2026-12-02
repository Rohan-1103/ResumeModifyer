"""Conditional scanned-page recovery. Recognized text is always an unverified candidate."""

import math
import tempfile
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import UUID

import pymupdf
from PIL import Image
from pydantic import ValidationError

from app.cdm.baseline import stable_node_id
from app.cdm.models import (
    BoundingBox,
    Document,
    DocumentWarning,
    Evidence,
    Paragraph,
    SourceReference,
    Style,
    TextRun,
)
from app.parsing.contracts import Reason
from app.parsing.ocr_contracts import OCRLimits, OCRPage, OCRReason, OCRResult, OCRWord
from app.parsing.ocr_engine import (
    InvalidOCR,
    OCRResourceLimit,
    OCRTimeout,
    OCRUnavailable,
    recognize,
)
from app.parsing.pdf import extract_pdf, reading_order
from app.uploads.worker import pdf as inspect_pdf

DEFAULT_LIMITS = OCRLimits()


def render_page(page: Any, path: Path, limits: OCRLimits) -> tuple[int, int, bool]:
    width, height = float(page.rect.width), float(page.rect.height)
    scale = min(
        limits.dpi / 72,
        limits.max_dimension / max(width, height),
        math.sqrt(limits.max_pixels / (width * height)),
    )
    if math.ceil(width * scale) * math.ceil(height * scale) > limits.max_pixels:
        scale *= 0.99
    pixmap = page.get_pixmap(
        matrix=pymupdf.Matrix(scale, scale),  # type: ignore[no-untyped-call]
        colorspace=pymupdf.csRGB,
        alpha=False,
    )
    if (
        pixmap.width * pixmap.height > limits.max_pixels
        or max(pixmap.width, pixmap.height) > limits.max_dimension
    ):
        raise OCRResourceLimit
    with Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples) as image:
        with image.convert("L") as gray:
            histogram = gray.histogram()
        # Faint ink is still content: only an entirely white raster is certainly empty.
        blank = sum(histogram[:255]) == 0
        if not blank:
            image.save(path, format="PNG")
    return pixmap.width, pixmap.height, blank


def point_word(word: OCRWord, page: Any, width: int, height: int) -> OCRWord:
    b = word.bbox
    rect = pymupdf.Rect(  # type: ignore[no-untyped-call]
        b.x0 * page.rect.width / width,
        b.y0 * page.rect.height / height,
        b.x1 * page.rect.width / width,
        b.y1 * page.rect.height / height,
    )
    rect *= page.derotation_matrix
    return word.model_copy(
        update={
            "bbox": BoundingBox(
                x0=max(0.0, float(rect.x0)),
                y0=max(0.0, float(rect.y0)),
                x1=min(float(page.cropbox.width), float(rect.x1)),
                y1=min(float(page.cropbox.height), float(rect.y1)),
            )
        }
    )


def recovered_blocks(
    words: tuple[OCRWord, ...],
    identity: UUID,
    number: int,
    page_width: float,
    evidence: list[Evidence],
) -> tuple[Paragraph, ...]:
    groups: dict[tuple[int, int, int], list[OCRWord]] = {}
    for word in words:
        groups.setdefault((word.block, word.paragraph, word.line), []).append(word)
    items = []
    for key, group in groups.items():
        group.sort(key=lambda w: (w.order, w.bbox.x0))
        bounds = (
            min(w.bbox.x0 for w in group),
            min(w.bbox.y0 for w in group),
            max(w.bbox.x1 for w in group),
            max(w.bbox.y1 for w in group),
        )
        items.append((bounds, (key, group)))
    # Ambiguity is covered by the mandatory OCR/layout review boundary.
    ordered, _ = reading_order(items, page_width, set())
    blocks = []
    for index, (bounds, (_, group)) in enumerate(ordered):
        reference = SourceReference(
            page=number,
            bbox=BoundingBox(x0=bounds[0], y0=bounds[1], x1=bounds[2], y1=bounds[3]),
            confidence=sum(w.confidence * len(w.text) for w in group)
            / sum(len(w.text) for w in group),
        )
        runs = []
        for position, word in enumerate(group):
            word_ref = SourceReference(page=number, bbox=word.bbox, confidence=word.confidence)
            evidence_id = stable_node_id(identity, "ocr_evidence", word_ref, position)
            evidence.append(
                Evidence(evidence_id=evidence_id, kind="source", source_reference=word_ref)
            )
            runs.append(
                TextRun(
                    run_id=stable_node_id(identity, "ocr_word", word_ref, position),
                    text=(" " if position else "") + word.text,
                    style_ref="ocr_text",
                    source_reference=word_ref,
                    evidence_ids=(evidence_id,),
                )
            )
        blocks.append(
            Paragraph(
                block_id=stable_node_id(identity, "ocr_line", reference, index),
                type="paragraph",
                runs=tuple(runs),
                source_reference=reference,
                style_ref="ocr_text",
            )
        )
    return tuple(blocks)


def recover_pdf(path: Path, identity: UUID, limits: OCRLimits = DEFAULT_LIMITS) -> OCRResult:
    try:
        if path.stat().st_size > limits.max_bytes:
            return OCRResult(status="rejected", reasons=("FILE_LIMIT",))
        try:
            error = inspect_pdf(path, {"pages": limits.max_pages}).get("error")
        except (ValueError, RuntimeError):
            return OCRResult(status="invalid", reasons=("INVALID_PDF",))
        if error == "ACTIVE_CONTENT":
            return OCRResult(status="rejected", reasons=("UNSAFE_DOCUMENT",))
        content = path.read_bytes()
        native = extract_pdf(content, identity, limits, retain_scanned=True)
        if native.document is None:
            return OCRResult(status=native.status, reasons=native.reasons)
        selected = {
            m.page
            for m in native.pages
            if not m.characters or m.confidence < limits.native_min_confidence
        }
        if selected and not limits.enabled:
            return OCRResult(status="unsupported", reasons=("OCR_DISABLED",))
        if not selected:
            pages = tuple(
                OCRPage(page=m.page, status="native", confidence=m.confidence) for m in native.pages
            )
            if native.status == "parsed":
                return OCRResult(status="parsed", document=native.document, pages=pages)
            return OCRResult(
                status="needs_review",
                candidate=native.document,
                reasons=native.reasons,
                pages=pages,
            )
        evidence = list(native.document.evidence)
        sections = list(native.document.sections)
        reports = []
        reasons: set[Reason | OCRReason] = set()
        reasons.update(r for r in native.reasons if r != "OCR_REQUIRED")
        reasons.add("OCR_REVIEW_REQUIRED")
        total_words = total_characters = total_lines = 0
        with tempfile.TemporaryDirectory(prefix="ocr-", dir=path.parent) as directory:
            with pymupdf.open(stream=content, filetype="pdf") as pdf:  # type: ignore[no-untyped-call]
                for number, page in enumerate(pdf, 1):
                    if number not in selected:
                        reports.append(
                            OCRPage(
                                page=number,
                                status="native",
                                confidence=native.pages[number - 1].confidence,
                            )
                        )
                        total_characters += native.pages[number - 1].characters
                        total_lines += len(sections[number - 1].blocks)
                        continue
                    image = Path(directory) / f"page_{number}.png"
                    width, height, blank = render_page(page, image, limits)
                    words = () if blank else recognize(image, width, height, limits)
                    if image.exists():
                        image.unlink()
                    words = tuple(point_word(w, page, width, height) for w in words)
                    mean = (
                        (
                            sum(w.confidence * len(w.text) for w in words)
                            / sum(len(w.text) for w in words)
                        )
                        if words
                        else 0.0
                    )
                    low = mean < limits.min_mean_confidence or any(
                        w.confidence < limits.min_word_confidence for w in words
                    )
                    status = (
                        "empty"
                        if blank
                        else "unreadable"
                        if not words
                        else "low_confidence"
                        if low
                        else "ocr"
                    )
                    if blank:
                        reasons.add("EMPTY_PAGE")
                    elif not words:
                        reasons.add("UNREADABLE_PAGE")
                    elif low:
                        reasons.add("LOW_OCR_CONFIDENCE")
                    if not blank:
                        reasons.add("ORIENTATION_UNVERIFIED")
                    if page.rotation:
                        reasons.add("ROTATION_REVIEW_REQUIRED")
                    blocks = recovered_blocks(
                        words, identity, number, float(page.cropbox.width), evidence
                    )
                    total_words += len(words)
                    total_characters += sum(len(b.text or "") for b in blocks)
                    total_lines += len(blocks)
                    if (
                        total_words > limits.max_words
                        or total_characters > limits.max_characters
                        or total_lines > limits.max_lines
                    ):
                        raise OCRResourceLimit
                    sections[number - 1] = sections[number - 1].model_copy(
                        update={"blocks": blocks}
                    )
                    reports.append(
                        OCRPage(
                            page=number,
                            status=status,
                            words=words,
                            confidence=mean,
                            width_px=width,
                            height_px=height,
                            rotation_degrees=page.rotation,
                        )
                    )
        if all(p.status == "empty" for p in reports):
            return OCRResult(status="empty", reasons=("EMPTY_PAGE",), pages=tuple(reports))
        warnings = list(native.document.warnings)
        codes = {w.code for w in warnings}
        for code in ("FONT_UNAVAILABLE", "LAYOUT_REVIEW_REQUIRED", "UNSUPPORTED_LAYOUT"):
            if code not in codes:
                warnings.append(DocumentWarning(code=code))
        if (
            any(p.status in {"low_confidence", "unreadable"} for p in reports)
            and "LOW_CONFIDENCE" not in codes
        ):
            warnings.append(DocumentWarning(code="LOW_CONFIDENCE"))
        data = native.document.model_dump(mode="python")
        data.update(
            sections=tuple(sections),
            styles={
                **dict(native.document.styles),
                "ocr_text": Style(font_family=None, font_size_pt=None),
            },
            evidence=tuple(evidence),
            warnings=tuple(warnings),
            layout_status="unsupported",
            extraction_confidence=min(p.confidence for p in reports),
            source_sha256=sha256(content).hexdigest(),
        )
        candidate = Document.model_validate(data)
        return OCRResult(
            status="needs_review",
            candidate=candidate,
            reasons=tuple(sorted(reasons)),
            pages=tuple(reports),
        )
    except OCRTimeout:
        return OCRResult(status="rejected", reasons=("OCR_TIMEOUT",))
    except OCRUnavailable:
        return OCRResult(status="unsupported", reasons=("OCR_UNAVAILABLE",))
    except OCRResourceLimit:
        return OCRResult(status="rejected", reasons=("RESOURCE_LIMIT",))
    except ValidationError as error:
        if any(
            e["type"] == "document_limit"
            for e in error.errors(include_input=False, include_context=False)
        ):
            return OCRResult(status="rejected", reasons=("RESOURCE_LIMIT",))
        return OCRResult(status="invalid", reasons=("INVALID_OCR_OUTPUT",))
    except (InvalidOCR, ValueError, OSError, RuntimeError):
        return OCRResult(status="invalid", reasons=("INVALID_OCR_OUTPUT",))
