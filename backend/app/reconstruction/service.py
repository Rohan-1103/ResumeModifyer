"""Deterministic CDM adapter; no mutation, inference, storage or edit authority."""

from app.cdm.codec import document_data, load_document
from app.cdm.models import (
    Block,
    Document,
    ImageBlock,
    ListBlock,
    PageBreak,
    Paragraph,
    SectionBreak,
    Table,
)
from app.cdm.validation import models_in
from app.reconstruction.contracts import (
    EditablePage,
    MappedStyle,
    Placement,
    Reason,
    Reconstruction,
)
from app.sections.contracts import SectionAnalysis
from app.sections.service import digest, validate_analysis


class ReconstructionError(ValueError):
    """Only fixed non-content error codes cross this boundary."""


FONT_ALIASES = {
    "arial": "Arial",
    "helvetica": "Arial",
    "helvetica-bold": "Arial",
    "helvetica-oblique": "Arial",
    "helvetica-boldoblique": "Arial",
    "times new roman": "Times New Roman",
    "times-roman": "Times New Roman",
    "courier new": "Courier New",
    "courier": "Courier New",
}


def map_styles(document: Document) -> tuple[MappedStyle, ...]:
    result = []
    for key, style in document.styles.items():
        name = (style.font_family or "").strip().casefold()
        family = FONT_ALIASES.get(name, "Arial")
        result.append(
            MappedStyle(
                style_id=key,
                source=style,
                family=family,
                size_pt=style.font_size_pt or 11.0,
                substituted=name != family.casefold() or style.font_size_pt is None,
            )
        )
    return tuple(result)


def build_layout(document: Document, analysis: SectionAnalysis | None = None) -> Reconstruction:
    source = load_document(document_data(document))
    if analysis is not None:
        validate_analysis(source, analysis)
    nodes = list(models_in(source))
    if len(nodes) > 6000 or sum(p.width_pt * p.height_pt for p in source.layout.pages) > 60_000_000:
        raise ReconstructionError("RECONSTRUCTION_LIMIT")
    styles = map_styles(source)
    reasons: set[Reason] = {"RENDER_REQUIRED"}
    blocked = (
        source.layout_status == "unsupported"
        or any(w.code == "UNSUPPORTED_LAYOUT" for w in source.warnings)
        or any(p.rotation_degrees or len(p.columns) > 2 for p in source.layout.pages)
    )
    if blocked:
        reasons.add("UNSUPPORTED_LAYOUT")
    if source.extraction_confidence < 0.85 or any(
        w.code == "LOW_CONFIDENCE" for w in source.warnings
    ):
        reasons.add("UNVERIFIED_SOURCE")
    if any(s.substituted for s in styles):
        reasons.add("FONT_FALLBACK")
    if any(s.source.font_weight is None for s in styles):
        reasons.add("STYLE_REVIEW")
    if any(isinstance(n, ImageBlock) for n in nodes) or any(s.categories for s in source.sections):
        blocked = True
        reasons.add("UNSUPPORTED_BLOCK")
    for node in nodes:
        if isinstance(node, Table):
            if source.source_format == "pdf" or any(
                c.row_span != 1 or c.column_span != 1 or any(isinstance(b, Table) for b in c.blocks)
                for r in node.rows
                for c in r.cells
            ):
                blocked = True
                reasons.add("UNSUPPORTED_TABLE")
            else:
                reasons.add("TABLE_APPEARANCE_UNVERIFIED")
        if isinstance(node, ListBlock):
            reasons.add("NUMBERING_UNVERIFIED")
    pages: list[EditablePage] = []
    if source.source_format == "pdf":
        by_page: dict[int, list[Block]] = {p.page_number: [] for p in source.layout.pages}
        placements: dict[int, list[Placement]] = {p.page_number: [] for p in source.layout.pages}
        last_page = 0
        for section in source.sections:
            for block in section.blocks:
                ref = block.source_reference
                if (
                    not isinstance(block, Paragraph)
                    or ref is None
                    or ref.page is None
                    or ref.bbox is None
                ):
                    blocked = True
                    reasons.add("GEOMETRY_UNAVAILABLE")
                    continue
                page = source.layout.pages[ref.page - 1]
                box = ref.bbox
                columns = [c for c in page.columns if c.bbox.x0 <= box.x0 < c.bbox.x1]
                if (
                    len(columns) != 1
                    or ref.page < last_page
                    or box.x1 > page.width_pt
                    or box.y1 > page.height_pt
                ):
                    blocked = True
                    reasons.add("UNSUPPORTED_LAYOUT")
                    continue
                column = columns[0]
                # Preserve source extent; allow only measured whitespace within its column.
                if box.x1 > column.bbox.x1 + 0.5:
                    blocked = True
                    reasons.add("UNSUPPORTED_LAYOUT")
                    continue
                width = max(
                    box.x1 - box.x0,
                    min(column.bbox.x1, page.width_pt - page.margins_pt.right) - box.x0,
                )
                placements[ref.page].append(
                    Placement(
                        block_id=block.block_id,
                        column_id=column.column_id,
                        bounds=box,
                        width_pt=width,
                    )
                )
                by_page[ref.page].append(block)
                last_page = ref.page
        pages = [
            EditablePage(
                metadata=p,
                mode="positioned",
                blocks=tuple(by_page[p.page_number]),
                placements=tuple(placements[p.page_number]),
            )
            for p in source.layout.pages
        ]
    else:
        reasons.add("PAGINATION_UNVERIFIED")
        bodies = [
            s
            for s in source.sections
            if s.source_reference is None or s.source_reference.part == "word/document.xml"
        ]
        stories = [s for s in source.sections if s not in bodies]
        if (
            stories
            or len(bodies) != len(source.layout.pages)
            or any(isinstance(n, (PageBreak, SectionBreak)) for n in nodes)
        ):
            blocked = True
            reasons.add("UNSUPPORTED_LAYOUT")
        if not blocked:
            pages = [
                EditablePage(metadata=p, mode="flow", blocks=s.blocks)
                for p, s in zip(source.layout.pages, bodies, strict=True)
            ]
    if not any(s.blocks for s in source.sections):
        blocked = True
        reasons.add("UNSUPPORTED_BLOCK")
    review = reasons - {"RENDER_REQUIRED"}
    return Reconstruction(
        document_id=source.document_id,
        revision=source.revision,
        document_digest=digest(source),
        status="blocked" if blocked else "needs_review" if review else "candidate",
        reasons=tuple(sorted(reasons)),
        pages=() if blocked else tuple(pages),
        styles=styles,
        confidence=0.0 if blocked else min(source.extraction_confidence, 0.6 if review else 0.9),
    )


def validate_layout(document: Document, layout: Reconstruction) -> None:
    if layout != build_layout(document):
        raise ReconstructionError("STALE_OR_INVALID_RECONSTRUCTION")
