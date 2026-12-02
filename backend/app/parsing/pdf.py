"""PDF producer; run untrusted bytes only through parsing.service's bounded worker."""

import io
import math
from hashlib import sha256
from typing import Any
from uuid import UUID

import pdfplumber
import pymupdf
from pydantic import ValidationError

from app.cdm.baseline import stable_node_id
from app.cdm.models import (
    BoundingBox,
    Column,
    Document,
    DocumentWarning,
    Evidence,
    ImageAsset,
    ImageBlock,
    Layout,
    Link,
    Margins,
    Page,
    Paragraph,
    Section,
    SourceReference,
    Style,
    Table,
    TableCell,
    TableRow,
    TextRun,
)
from app.parsing.contracts import PageMetrics, ParseLimits, PDFParseResult, Reason

DEFAULT_LIMITS = ParseLimits()


class LimitExceeded(Exception):
    pass


def box(raw: Any, width: float, height: float) -> BoundingBox:
    values = tuple(float(v) for v in raw)
    if len(values) != 4 or not all(math.isfinite(v) for v in values):
        raise ValueError("Invalid geometry")
    return BoundingBox(
        x0=max(0.0, values[0]),
        y0=max(0.0, values[1]),
        x1=min(width, values[2]),
        y1=min(height, values[3]),
    )


def contains(outer: Any, inner: Any) -> bool:
    # Cell membership uses character/line center to tolerate font ascender overhang.
    x, y = (inner[0] + inner[2]) / 2, (inner[1] + inner[3]) / 2
    return bool(outer[0] <= x < outer[2] and outer[1] <= y < outer[3])


def read_lines(page: Any, reasons: set[Reason], limits: ParseLimits) -> tuple[list[Any], int]:
    traces = page.get_texttrace()
    if any(t["type"] == 3 or t["opacity"] < 0.05 for t in traces):
        reasons.add("HIDDEN_TEXT")
    links = []
    for link in page.get_links():
        if link["kind"] != pymupdf.LINK_URI:
            reasons.add("UNSAFE_LINK")
            continue
        try:
            link_destination = Link(url=link["uri"])
        except (ValidationError, KeyError):
            reasons.add("UNSAFE_LINK")
            continue
        links.append((link["from"], link_destination))
    lines = []
    characters = suspects = 0
    # Unknown Unicode must remain a replacement glyph, never masquerade as a Unicode CID.
    flags = pymupdf.TEXTFLAGS_RAWDICT & ~(
        pymupdf.TEXT_PRESERVE_IMAGES | pymupdf.TEXT_USE_CID_FOR_UNKNOWN_UNICODE
    )
    for group in page.get_text("rawdict", flags=flags)["blocks"]:
        for line in group.get("lines", []):
            if tuple(line["dir"]) != (1.0, 0.0):
                reasons.add("UNSUPPORTED_LAYOUT")
            runs: list[dict[str, Any]] = []
            for span in line["spans"]:
                font = span["font"]
                size: float | None = float(span["size"])
                if not font or size is None or not 0 < size <= 144:
                    reasons.add("FONT_ENCODING")
                    font, size = None, None
                color = f"#{span['color']:06X}"
                if color == "#FFFFFF" or span.get("alpha", 255) < 13:
                    reasons.add("HIDDEN_TEXT")
                style = Style(
                    font_family=font,
                    font_size_pt=size,
                    font_weight=700 if span["flags"] & 16 else 400,
                    italic=bool(span["flags"] & 2),
                    color=color,
                    alignment="center"
                    if abs(line["bbox"][0] + line["bbox"][2] - float(page.cropbox.width)) < 4
                    else "left",
                )
                for char in span["chars"]:
                    text = char["c"]
                    characters += len(text)
                    if characters > limits.max_characters:
                        raise LimitExceeded
                    suspect = any(ord(c) < 32 and c not in "\t\r\n" or c == "\ufffd" for c in text)
                    if suspect:
                        suspects += len(text)
                        reasons.add("FONT_ENCODING")
                        # Invalid controls have no legal CDM representation: make loss explicit.
                        text = "".join(
                            "\ufffd" if ord(c) < 32 and c not in "\t\r\n" else c for c in text
                        )
                    destination = next(
                        (d for rect, d in links if contains(rect, char["bbox"])), None
                    )
                    if runs and runs[-1]["style"] == style and runs[-1]["link"] == destination:
                        runs[-1]["text"] += text
                        old = runs[-1]["bbox"]
                        new = char["bbox"]
                        runs[-1]["bbox"] = (
                            min(old[0], new[0]),
                            min(old[1], new[1]),
                            max(old[2], new[2]),
                            max(old[3], new[3]),
                        )
                    else:
                        runs.append(
                            {
                                "text": text,
                                "style": style,
                                "link": destination,
                                "bbox": char["bbox"],
                            }
                        )
            if runs:
                lines.append({"bbox": line["bbox"], "runs": runs})
                if len(lines) > limits.max_lines:
                    raise LimitExceeded
    return lines, suspects


def reading_order(items: list[Any], width: float, reasons: set[Reason]) -> tuple[list[Any], bool]:
    for i, a in enumerate(items):
        for b in items[i + 1 :]:
            dx = min(a[0][2], b[0][2]) - max(a[0][0], b[0][0])
            dy = min(a[0][3], b[0][3]) - max(a[0][1], b[0][1])
            if dx > 2 and dy > min(a[0][3] - a[0][1], b[0][3] - b[0][1]) * 0.5:
                reasons.add("AMBIGUOUS_READING_ORDER")
    middle = width / 2
    left = [v for v in items if v[0][2] < middle - 6]
    right = [v for v in items if v[0][0] >= middle]
    crossing = [v for v in items if v not in left and v not in right]
    for side in (left, right):
        if any(
            a[0][2] + 12 < b[0][0] and min(a[0][3], b[0][3]) > max(a[0][1], b[0][1])
            for a in side
            for b in side
        ):
            reasons.add("AMBIGUOUS_READING_ORDER")
    if (
        not left
        or not right
        or (
            min(max(v[0][3] for v in left), max(v[0][3] for v in right))
            <= max(min(v[0][1] for v in left), min(v[0][1] for v in right))
        )
    ):
        return sorted(items, key=lambda v: (v[0][1], v[0][0])), False
    top = min(v[0][1] for v in left + right)
    bottom = max(v[0][3] for v in left + right)
    header = [v for v in crossing if v[0][3] <= top]
    footer = [v for v in crossing if v[0][1] >= bottom]
    if len(header) + len(footer) != len(crossing):
        reasons.add("AMBIGUOUS_READING_ORDER")
        return sorted(items, key=lambda v: (v[0][1], v[0][0])), False
    key = lambda v: (v[0][1], v[0][0])  # noqa: E731
    return sorted(header, key=key) + sorted(left, key=key) + sorted(right, key=key) + sorted(
        footer, key=key
    ), True


class Producer:
    def __init__(self, identity: UUID) -> None:
        self.identity = identity
        self.styles = {"body": Style(font_family="Helvetica", font_size_pt=11.0)}
        self.evidence: list[Evidence] = []
        self.assets: list[ImageAsset] = []
        self.ordinal = 0

    def identifier(self, kind: str, reference: SourceReference) -> str:
        self.ordinal += 1
        return stable_node_id(self.identity, kind, reference, self.ordinal)

    def location(self, raw: Any, number: int, width: float, height: float) -> SourceReference:
        return SourceReference(page=number, bbox=box(raw, width, height))

    def paragraph(self, line: Any, number: int, width: float, height: float) -> Paragraph:
        reference = self.location(line["bbox"], number, width, height)
        evidence_id = self.identifier("evidence", reference)
        self.evidence.append(
            Evidence(evidence_id=evidence_id, kind="source", source_reference=reference)
        )
        runs = []
        for raw in line["runs"]:
            style_id = next((k for k, v in self.styles.items() if v == raw["style"]), None)
            if style_id is None:
                style_id = f"style_{len(self.styles)}"
                self.styles[style_id] = raw["style"]
            run_ref = self.location(raw["bbox"], number, width, height)
            runs.append(
                TextRun(
                    run_id=self.identifier("run", run_ref),
                    text=raw["text"],
                    style_ref=style_id,
                    link=raw["link"],
                    source_reference=run_ref,
                    evidence_ids=(evidence_id,),
                )
            )
        return Paragraph(
            block_id=self.identifier("paragraph", reference),
            type="paragraph",
            runs=tuple(runs),
            source_reference=reference,
            evidence_ids=(evidence_id,),
        )

    def tables(
        self,
        page: Any,
        lines: list[Any],
        number: int,
        width: float,
        height: float,
        reasons: set[Reason],
    ) -> tuple[list[Any], list[Any]]:
        items: list[Any] = []
        remaining = list(lines)
        for found in page.find_tables():
            rows = found.rows
            # Only complete rectangular grids are supported. Keep all original lines on fallback.
            cells = [row.cells for row in rows]
            if (
                not cells
                or len(cells) > 200
                or not 1 <= len(cells[0]) <= 30
                or any(len(row) != len(cells[0]) or any(c is None for c in row) for row in cells)
            ):
                reasons.add("UNSUPPORTED_TABLE")
                continue
            if any(
                (c[0], c[2]) != (cells[0][i][0], cells[0][i][2])
                for row in cells
                for i, c in enumerate(row)
            ):
                reasons.add("UNSUPPORTED_TABLE")
                continue
            selected = [v for v in remaining if contains(found.bbox, v["bbox"])]
            if any(
                sum(contains(c, v["bbox"]) for row in cells for c in row) != 1
                or any(
                    v["bbox"][0] < c[0] - 2 or v["bbox"][2] > c[2] + 2
                    for row in cells
                    for c in row
                    if contains(c, v["bbox"])
                )
                for v in selected
            ):
                reasons.add("UNSUPPORTED_TABLE")
                continue
            reference = self.location(found.bbox, number, width, height)
            table_rows = []
            for row in cells:
                table_cells = []
                for col, rect in enumerate(row):
                    content = sorted(
                        [v for v in selected if contains(rect, v["bbox"])],
                        key=lambda v: (v["bbox"][1], v["bbox"][0]),
                    )
                    cell_ref = self.location(rect, number, width, height)
                    table_cells.append(
                        TableCell(
                            cell_id=self.identifier("cell", cell_ref),
                            column=col,
                            source_reference=cell_ref,
                            blocks=tuple(self.paragraph(v, number, width, height) for v in content),
                        )
                    )
                table_rows.append(
                    TableRow(row_id=self.identifier("row", reference), cells=tuple(table_cells))
                )
            table = Table(
                block_id=self.identifier("table", reference),
                type="table",
                source_reference=reference,
                rows=tuple(table_rows),
                column_widths_pt=tuple(float(c[2] - c[0]) for c in cells[0]),
            )
            items.append((found.bbox, table))
            remaining = [v for v in remaining if v not in selected]
        return items, remaining

    def images(
        self, page: Any, number: int, width: float, height: float, reasons: set[Reason]
    ) -> list[Any]:
        items = []
        for image in page.get_image_info(xrefs=True):
            reasons.add("UNSUPPORTED_GRAPHICS")
            if not image["xref"]:
                reasons.add("UNSUPPORTED_IMAGE")
                continue
            raw = page.parent.extract_image(image["xref"])
            mime = {"png": "image/png", "jpeg": "image/jpeg"}.get(raw["ext"])
            if mime is None or raw["width"] * raw["height"] > 100_000_000:
                reasons.add("UNSUPPORTED_IMAGE")
                continue
            reference = self.location(image["bbox"], number, width, height)
            assert reference.bbox is not None
            asset = ImageAsset(
                asset_id=self.identifier("asset", reference),
                sha256=sha256(raw["image"]).hexdigest(),
                mime_type=mime,
                width_px=raw["width"],
                height_px=raw["height"],
            )
            self.assets.append(asset)
            items.append(
                (
                    image["bbox"],
                    ImageBlock(
                        block_id=self.identifier("image", reference),
                        type="image",
                        asset_id=asset.asset_id,
                        source_reference=reference,
                        width_pt=reference.bbox.x1 - reference.bbox.x0,
                        height_pt=reference.bbox.y1 - reference.bbox.y0,
                    ),
                )
            )
        return items


def extract_pdf(
    content: bytes,
    document_id: UUID,
    limits: ParseLimits = DEFAULT_LIMITS,
    *,
    retain_scanned: bool = False,
) -> PDFParseResult:
    """Worker-only synchronous extraction. Public callers use the isolated async service."""
    if len(content) > limits.max_bytes:
        return PDFParseResult(status="rejected", reasons=("FILE_LIMIT",))
    if not content.startswith(b"%PDF-") or not content.rstrip().endswith(b"%%EOF"):
        return PDFParseResult(status="invalid", reasons=("INVALID_PDF",))
    pymupdf.TOOLS.mupdf_display_errors(False)  # type: ignore[no-untyped-call]
    pymupdf.TOOLS.mupdf_display_warnings(False)  # type: ignore[no-untyped-call]
    try:
        return _extract(content, document_id, limits, retain_scanned=retain_scanned)
    except LimitExceeded:
        return PDFParseResult(status="rejected", reasons=("RESOURCE_LIMIT",))
    except Exception:
        # Native/PDF validation exceptions must never expose document text or raw internals.
        return PDFParseResult(status="invalid", reasons=("INVALID_PDF",))


def _extract(
    content: bytes, identity: UUID, limits: ParseLimits, *, retain_scanned: bool = False
) -> PDFParseResult:
    with pymupdf.open(stream=content, filetype="pdf") as pdf:  # type: ignore[no-untyped-call]
        if pdf.needs_pass or pdf.is_encrypted:
            return PDFParseResult(status="invalid", reasons=("ENCRYPTED_PDF",))
        if not 1 <= len(pdf) <= limits.max_pages:
            return PDFParseResult(status="rejected", reasons=("PAGE_LIMIT",))
        if pdf.is_repaired:
            return PDFParseResult(status="invalid", reasons=("INVALID_PDF",))
        producer = Producer(identity)
        reasons: set[Reason] = set()
        pages, sections, metrics = [], [], []
        total_chars = total_lines = 0
        with pdfplumber.open(io.BytesIO(content)) as plumber:
            for number, page in enumerate(pdf, 1):
                width, height = float(page.cropbox.width), float(page.cropbox.height)
                lines, suspects = read_lines(page, reasons, limits)
                if suspects:
                    reasons.add("FONT_ENCODING")
                count = sum(len(r["text"]) for v in lines for r in v["runs"])
                total_chars += count
                total_lines += len(lines)
                if total_chars > limits.max_characters or total_lines > limits.max_lines:
                    raise LimitExceeded
                if not any(r["text"].strip() for v in lines for r in v["runs"]):
                    reasons.add("OCR_REQUIRED")
                confidence = max(0.0, 1 - suspects / count) if count else 0.0
                drawings = len(page.get_drawings())
                image_count = len(page.get_image_info())
                metrics.append(
                    PageMetrics(
                        page=number,
                        characters=count,
                        suspect_characters=suspects,
                        images=image_count,
                        drawings=drawings,
                        confidence=confidence,
                    )
                )
                items: list[Any]
                if page.rotation:
                    reasons.add("UNSUPPORTED_LAYOUT")
                    items, rest = [], lines
                else:
                    items, rest = producer.tables(
                        plumber.pages[number - 1], lines, number, width, height, reasons
                    )
                if drawings and (
                    not items
                    or any(
                        not any(
                            rect[0] - 2 <= drawing["rect"].x0
                            and rect[1] - 2 <= drawing["rect"].y0
                            and rect[2] + 2 >= drawing["rect"].x1
                            and rect[3] + 2 >= drawing["rect"].y1
                            for rect, _ in items
                        )
                        for drawing in page.get_drawings()
                    )
                ):
                    reasons.add("UNSUPPORTED_GRAPHICS")
                items += [(v["bbox"], producer.paragraph(v, number, width, height)) for v in rest]
                items += producer.images(page, number, width, height, reasons)
                ordered, two_columns = reading_order(items, width, reasons)
                columns: tuple[Column, ...] = (
                    Column(
                        column_id=f"column_{number}_left",
                        bbox=BoundingBox(x0=0.0, y0=0.0, x1=width / 2, y1=height),
                    ),
                    Column(
                        column_id=f"column_{number}_right",
                        bbox=BoundingBox(x0=width / 2, y0=0.0, x1=width, y1=height),
                    ),
                )
                if not two_columns:
                    columns = (
                        Column(
                            column_id=f"column_{number}",
                            bbox=BoundingBox(x0=0.0, y0=0.0, x1=width, y1=height),
                        ),
                    )
                pages.append(
                    Page(
                        page_number=number,
                        width_pt=width,
                        height_pt=height,
                        orientation="portrait" if width <= height else "landscape",
                        margins_pt=Margins(
                            top=min((max(0.0, v[0][1]) for v in items), default=0.0),
                            bottom=height
                            - max((min(height, v[0][3]) for v in items), default=height),
                            left=min((max(0.0, v[0][0]) for v in items), default=0.0),
                            right=width - max((min(width, v[0][2]) for v in items), default=width),
                        ),
                        columns=columns,
                        rotation_degrees=page.rotation,
                    )
                )
                sections.append(
                    Section(
                        section_id=f"page_{number}_content",
                        section_type="unknown",
                        original_heading="",
                        blocks=tuple(v[1] for v in ordered),
                    )
                )
        if "OCR_REQUIRED" in reasons and not retain_scanned:
            return PDFParseResult(
                status="ocr_required", reasons=tuple(sorted(reasons)), pages=tuple(metrics)
            )
        warnings = [DocumentWarning(code="LAYOUT_REVIEW_REQUIRED")]
        if reasons:
            warnings.append(DocumentWarning(code="LOW_CONFIDENCE"))
        if any(s.font_family is None or s.font_size_pt is None for s in producer.styles.values()):
            warnings.append(DocumentWarning(code="FONT_UNAVAILABLE"))
        unsupported = bool(
            reasons
            & {
                "UNSUPPORTED_LAYOUT",
                "AMBIGUOUS_READING_ORDER",
                "UNSUPPORTED_GRAPHICS",
                "UNSUPPORTED_IMAGE",
                "UNSUPPORTED_TABLE",
            }
        )
        if unsupported:
            warnings.append(DocumentWarning(code="UNSUPPORTED_LAYOUT"))
        document = Document(
            schema_version="1.0",
            document_id=identity,
            source_format="pdf",
            source_sha256=sha256(content).hexdigest(),
            revision=1,
            layout=Layout(pages=tuple(pages), page_count_verified=True),
            styles=producer.styles,
            sections=tuple(sections),
            evidence=tuple(producer.evidence),
            assets=tuple(producer.assets),
            extraction_confidence=min(m.confidence for m in metrics),
            layout_status="unsupported" if unsupported else "unassessed",
            warnings=tuple(warnings),
        )
        return PDFParseResult(
            status="needs_review" if reasons else "parsed",
            document=document,
            reasons=tuple(sorted(reasons)),
            pages=tuple(metrics),
        )
