"""Text, geometry and raster comparisons independent of the fixture generator."""

from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np
import pymupdf as fitz

from .export_pdf import normalized
from .models import CDM, DocumentError, Page


def pdf_text(path: Path) -> str:
    with fitz.open(path) as pdf:
        return normalized(p.get_text(sort=False) for p in pdf)


def geometry_from_render(document: CDM, reference: Path) -> CDM:
    """DOCX page geometry is measured through Word, not guessed from paragraphs."""
    blocks = []
    with fitz.open(reference) as pdf:
        occurrences: dict[str, int] = defaultdict(int)
        for block in document.blocks:
            matches: list[tuple[int, fitz.Rect]] = []
            for index, page in enumerate(pdf):
                for group in page.get_text("dict")["blocks"]:
                    for line in group.get("lines", []):
                        text = "".join(s["text"] for s in line["spans"]).strip()
                        if text == block.text:
                            matches.append((index, fitz.Rect(line["bbox"])))
            occurrence = occurrences[block.text]
            occurrences[block.text] += 1
            if len(matches) <= occurrence:
                raise DocumentError("DOCX_RENDER_TEXT_NOT_LOCATED: " + block.id)
            index, rect = matches[occurrence]
            blocks.append(
                replace(
                    block, page=index, x=rect.x0, y=rect.y0, width=rect.width, height=rect.height
                )
            )
        pages = tuple(
            Page(p.rect.width, p.rect.height, margins=document.pages[0].margins) for p in pdf
        )
    return replace(
        document, blocks=tuple(blocks), pages=pages, warnings=("DOCX_GEOMETRY_MEASURED_WITH_WORD",)
    )


def compare(reference: Path, candidate: Path, directory: Path, tolerance: float) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    page_metrics = []
    displacement, font_delta = [], []
    missing = []
    with fitz.open(reference) as original, fitz.open(candidate) as output:
        for pi, page in enumerate(original):
            before = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            before.save(directory / f"original-{pi + 1}.png")
            if pi >= len(output):
                missing.append(f"page:{pi + 1}")
                continue
            actual = output[pi]
            after = actual.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            after.save(directory / f"output-{pi + 1}.png")
            height, width = max(before.height, after.height), max(before.width, after.width)
            a = np.full((height, width, 3), 255, dtype=np.int16)
            b = a.copy()
            a[: before.height, : before.width] = np.frombuffer(
                before.samples, dtype=np.uint8
            ).reshape(before.height, before.width, 3)
            b[: after.height, : after.width] = np.frombuffer(after.samples, dtype=np.uint8).reshape(
                after.height, after.width, 3
            )
            difference = np.abs(a - b)
            raster: dict = {
                "mean_absolute_channel_difference": round(float(difference.mean()), 6),
                "changed_channel_fraction": round(float((difference > 10).mean()), 6),
                "comparison_canvas": "144 DPI; top-left aligned; white padding for page rounding",
            }
            original_spans = [
                s
                for group in page.get_text("dict")["blocks"]
                for line in group.get("lines", [])
                for s in line["spans"]
                if s["text"].strip()
            ]
            actual_spans = [
                s
                for group in actual.get_text("dict")["blocks"]
                for line in group.get("lines", [])
                for s in line["spans"]
                if s["text"].strip()
            ]
            occurrences: dict[str, int] = defaultdict(int)
            for span in original_spans:
                text = span["text"].strip()
                matches = [s for s in actual_spans if s["text"].strip() == text]
                nth = occurrences[text]
                occurrences[text] += 1
                if len(matches) <= nth:
                    missing.append(text)
                    continue
                other = matches[nth]
                displacement.append(max(abs(span["bbox"][j] - other["bbox"][j]) for j in (0, 1)))
                font_delta.append(abs(span["size"] - other["size"]))
            # Drawing count makes dropped table borders/graphics visible to the gate.
            page_metrics.append(
                {
                    "page": pi + 1,
                    **raster,
                    "width_error_pt": abs(page.rect.width - actual.rect.width),
                    "height_error_pt": abs(page.rect.height - actual.rect.height),
                    "source_drawings": len(page.get_drawings()),
                    "output_drawings": len(actual.get_drawings()),
                }
            )
        pages_equal = len(original) == len(output)
    text_equal = pdf_text(reference) == pdf_text(candidate)
    max_displacement = max(displacement, default=None)
    max_font_delta = max(font_delta, default=None)
    passed = bool(
        pages_equal
        and text_equal
        and not missing
        and max_displacement is not None
        and max_displacement <= tolerance
        and max_font_delta is not None
        and max_font_delta <= 0.5
        and all(
            p["width_error_pt"] <= 1
            and p["height_error_pt"] <= 1
            and p["source_drawings"] == p["output_drawings"]
            for p in page_metrics
        )
    )
    return {
        "passed": passed,
        "page_count_equal": pages_equal,
        "logical_text_equal": text_equal,
        "max_landmark_displacement_pt": max_displacement,
        "max_font_size_delta_pt": max_font_delta,
        "missing_span_matches": missing,
        "geometry_tolerance_pt": tolerance,
        "pages": page_metrics,
        "visual_review": "pending",
        "raster_threshold": "uncalibrated; statistics only",
    }
