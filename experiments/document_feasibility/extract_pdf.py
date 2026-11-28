"""Bounded PDF inspection. Support is a reconstruction candidate, not a fidelity claim."""

from hashlib import sha256
from pathlib import Path

import pymupdf as fitz

from .models import CDM, DEFAULT_LIMITS, Block, Extraction, Limits, Page, classify, read_source


def extract_pdf(path: Path, limits: Limits = DEFAULT_LIMITS) -> Extraction:
    try:
        data = read_source(path, limits)
        if not data.startswith(b"%PDF-"):
            return Extraction("invalid", ("INVALID_DOCUMENT: PDF signature",))
        with fitz.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                return Extraction("invalid", ("ENCRYPTED_INPUT",))
            if len(pdf) > limits.pages:
                return Extraction("invalid", ("LIMIT_EXCEEDED: page count",))
            pages: list[Page] = []
            blocks: list[Block] = []
            warnings: list[str] = []
            reasons: set[str] = set()
            for index, page in enumerate(pdf):
                if page.get_images():
                    reasons.add(
                        "UNSUPPORTED_GRAPHICS" if page.get_text().strip() else "OCR_REQUIRED"
                    )
                if page.get_drawings():
                    reasons.add("UNSUPPORTED_GRAPHICS")
                raw = []
                for group in page.get_text("dict")["blocks"]:
                    for line in group.get("lines", []):
                        spans = line["spans"]
                        text = "".join(s["text"] for s in spans).strip()
                        if not text:
                            continue
                        if tuple(line["dir"]) != (1.0, 0.0):
                            reasons.add("AMBIGUOUS_READING_ORDER")
                        x0, y0, x1, y1 = line["bbox"]
                        first = spans[0]
                        if any(
                            s["font"] != first["font"] or s["size"] != first["size"] for s in spans
                        ):
                            reasons.add("UNSUPPORTED_INLINE_STYLES")
                        font = first["font"]
                        if font.startswith("Helvetica"):
                            warnings.append(
                                "FONT_SUBSTITUTION: Helvetica rendered with Arial; measure drift"
                            )
                        if font not in {
                            "Arial",
                            "Arial-BoldMT",
                            "ArialMT",
                            "Helvetica",
                            "Helvetica-Bold",
                        }:
                            reasons.add("FONT_SUBSTITUTION")
                        raw.append(
                            Block(
                                "",
                                text,
                                "unknown",
                                index,
                                x0,
                                y0,
                                x1 - x0,
                                y1 - y0,
                                font,
                                first["size"],
                                bool(first["flags"] & 16),
                                f"{first['color']:06x}",
                            )
                        )
                # Restrict two-column inference to a clear whitespace gutter.
                middle = page.rect.width / 2
                left = [b for b in raw if b.x < middle and b.x + b.width < middle - 6]
                right = [b for b in raw if b.x >= middle]
                crossing = [b for b in raw if b.x < middle <= b.x + b.width]
                columns = 2 if left and right else 1
                if columns == 2:
                    header_bottom = min(b.y for b in right)
                    if any(b.y >= header_bottom for b in crossing):
                        reasons.add("AMBIGUOUS_READING_ORDER")
                    header = [b for b in raw if b.y < header_bottom - 2]
                    ordered = sorted(header, key=lambda b: (b.y, b.x))
                    ordered += sorted([b for b in left if b not in header], key=lambda b: b.y)
                    ordered += sorted([b for b in right if b not in header], key=lambda b: b.y)
                else:
                    ordered = sorted(raw, key=lambda b: (b.y, b.x))
                from dataclasses import replace

                for block in ordered:
                    blocks.append(replace(block, id=f"b{len(blocks):04}"))
                pages.append(Page(page.rect.width, page.rect.height, columns))
            if not blocks:
                reasons.add("OCR_REQUIRED")
            document = CDM(
                str(path.resolve()),
                sha256(data).hexdigest(),
                "pdf",
                tuple(pages),
                classify(blocks),
                warnings=tuple(warnings),
            )
            return Extraction(
                "unsupported" if reasons else "supported", tuple(sorted(reasons)), document
            )
    except (ValueError, RuntimeError, OSError) as exc:
        return Extraction("invalid", (f"INVALID_DOCUMENT: {type(exc).__name__}",))
