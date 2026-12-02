from uuid import UUID

import pymupdf
import pytest

from app.cdm.models import (
    ImageAsset,
    ImageBlock,
    PageBreak,
    Section,
    SectionBreak,
    SourceReference,
    Table,
    TableCell,
    TableRow,
    TextRun,
)
from app.parsing.pdf import extract_pdf
from app.reconstruction.contracts import RenderedDocument
from app.reconstruction.fidelity import compare_pdf
from app.reconstruction.html import logical_text, to_html
from app.reconstruction.service import ReconstructionError, build_layout
from app.sections.service import identify_sections

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "kind", ["geometry", "break", "image", "columns", "rotation", "empty", "categories"]
)
def test_unsupported_source_cases(layout_document, kind):
    doc = layout_document()
    section = doc.sections[0]
    if kind == "geometry":
        doc = doc.model_copy(
            update={
                "sections": (
                    section.model_copy(
                        update={
                            "blocks": (
                                section.blocks[0].model_copy(update={"source_reference": None}),
                            )
                        }
                    ),
                )
            }
        )
    elif kind == "break":
        doc = doc.model_copy(
            update={
                "sections": (
                    section.model_copy(
                        update={"blocks": (PageBreak(block_id="br", type="page_break"),)}
                    ),
                )
            }
        )
    elif kind == "image":
        image = ImageBlock(
            block_id="image", type="image", asset_id="asset", width_pt=20.0, height_pt=20.0
        )
        doc = doc.model_copy(
            update={
                "assets": (
                    ImageAsset(
                        asset_id="asset",
                        sha256="a" * 64,
                        mime_type="image/png",
                        width_px=20,
                        height_px=20,
                    ),
                ),
                "sections": (section.model_copy(update={"blocks": (image,)}),),
            }
        )
    elif kind == "rotation":
        page = doc.layout.pages[0].model_copy(update={"rotation_degrees": 90})
        doc = doc.model_copy(update={"layout": doc.layout.model_copy(update={"pages": (page,)})})
    elif kind == "columns":
        from app.cdm.models import BoundingBox, Column

        page = doc.layout.pages[0].model_copy(
            update={
                "columns": tuple(
                    Column(
                        column_id=f"third_{i}",
                        bbox=BoundingBox(
                            x0=float(i * 200), x1=float((i + 1) * 200), y0=0.0, y1=800.0
                        ),
                    )
                    for i in range(3)
                )
            }
        )
        doc = doc.model_copy(update={"layout": doc.layout.model_copy(update={"pages": (page,)})})
    elif kind == "categories":
        from app.cdm.models import SkillCategory

        doc = doc.model_copy(
            update={
                "sections": (
                    Section(
                        section_id="skills",
                        section_type="technical_skills",
                        original_heading="Skills",
                        categories=(
                            SkillCategory(category_id="cat", name="Tools", skills=("Git",)),
                        ),
                    ),
                )
            }
        )
    else:
        doc = doc.model_copy(update={"sections": (section.model_copy(update={"blocks": ()}),)})
    assert build_layout(doc).status == "blocked"


def test_table_merge_and_nested_are_blocked(layout_document):
    doc = layout_document(source_format="docx")
    table = Table(
        block_id="table",
        type="table",
        column_widths_pt=(100.0, 100.0),
        rows=(
            TableRow(
                row_id="row",
                cells=(
                    TableCell(
                        cell_id="cell", column=0, column_span=2, blocks=doc.sections[0].blocks
                    ),
                ),
            ),
        ),
    )
    doc = doc.model_copy(
        update={"sections": (doc.sections[0].model_copy(update={"blocks": (table,)}),)}
    )
    assert "UNSUPPORTED_TABLE" in build_layout(doc).reasons


def test_docx_stories_and_breaks_are_not_lost(layout_document):
    doc = layout_document(source_format="docx")
    story = Section(
        section_id="story",
        section_type="header",
        original_heading="",
        source_reference=SourceReference(part="word/header1.xml"),
        blocks=(),
    )
    assert (
        build_layout(doc.model_copy(update={"sections": (*doc.sections, story)})).status
        == "blocked"
    )
    for block in (
        PageBreak(block_id="br", type="page_break"),
        SectionBreak(block_id="br", type="section_break", break_kind="continuous"),
    ):
        changed = doc.model_copy(
            update={"sections": (doc.sections[0].model_copy(update={"blocks": (block,)}),)}
        )
        assert build_layout(changed).status == "blocked"


def test_low_confidence_unknown_weight_and_inline_styles(layout_document):
    doc = layout_document(texts=("Exact",))
    first = doc.sections[0].blocks[0]
    run = TextRun(run_id="run", text="Exact", style_ref="heading")
    first = first.model_copy(update={"runs": (run,)})
    style = doc.styles["body"].model_copy(
        update={"font_weight": None, "italic": True, "underline": True, "line_height_pt": 14.0}
    )
    doc = doc.model_copy(
        update={
            "extraction_confidence": 0.5,
            "styles": {**doc.styles, "body": style},
            "sections": (doc.sections[0].model_copy(update={"blocks": (first,)}),),
        }
    )
    plan = build_layout(doc, identify_sections(doc))
    assert {"STYLE_REVIEW", "UNVERIFIED_SOURCE"} <= set(plan.reasons)
    html = to_html(doc, plan)
    assert 'data-run-id="run"' in html and "line-height:14.0pt" in html
    assert logical_text((PageBreak(block_id="br", type="page_break"),)) == ()


def test_plan_work_budget(layout_document):
    doc = layout_document()
    page = doc.layout.pages[0]
    from app.cdm.models import BoundingBox, Column, Margins

    large = page.model_copy(
        update={
            "width_pt": 14000.0,
            "height_pt": 14000.0,
            "margins_pt": Margins(top=1.0, bottom=1.0, left=1.0, right=1.0),
            "columns": (
                Column(column_id="large", bbox=BoundingBox(x0=0.0, y0=0.0, x1=14000.0, y1=14000.0)),
            ),
        }
    )
    doc = doc.model_copy(update={"layout": doc.layout.model_copy(update={"pages": (large,)})})
    with pytest.raises(ReconstructionError, match="LIMIT"):
        build_layout(doc)


@pytest.fixture
def fidelity_source():
    def make(text="Original text", x=40, size=11, width=300, height=400, draw=False, extra=False):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=width, height=height)
            page.insert_text((x, 70), text, fontsize=size)
            if draw:
                page.draw_rect(pymupdf.Rect(10, 10, 20, 20))
            if extra:
                pdf.new_page(width=width, height=height)
            return pdf.tobytes()

    return make


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"x": 60}, "GEOMETRY_MISMATCH"),
        ({"size": 13}, "FONT_MISMATCH"),
        ({"text": "Missing original"}, "TEXT_MISMATCH"),
        ({"extra": True}, "PAGE_COUNT_MISMATCH"),
        ({"width": 320}, "PAGE_SIZE_MISMATCH"),
        ({"draw": True}, "DRAWINGS_MISMATCH"),
    ],
)
def test_fidelity_rejects_changed_rendered_pages(fidelity_source, change, reason):
    source = fidelity_source()
    doc = extract_pdf(source, UUID(int=99)).document
    plan = build_layout(doc)
    result = RenderedDocument(
        document_digest=plan.document_digest,
        pdf=fidelity_source(**change),
        browser_version="synthetic test",
    )
    report = compare_pdf(doc, plan, result, source)
    assert not report.passed and reason in report.reasons


def test_fidelity_source_and_invalid_pdf_rejected(fidelity_source):
    source = fidelity_source()
    doc = extract_pdf(source, UUID(int=99)).document
    plan = build_layout(doc)
    result = RenderedDocument(
        document_digest=plan.document_digest, pdf=b"invalid", browser_version="synthetic test"
    )
    with pytest.raises(ReconstructionError, match="SOURCE_MISMATCH"):
        compare_pdf(doc, plan, result, b"other original")
    with pytest.raises(ReconstructionError, match="INVALID_PDF"):
        compare_pdf(doc, plan, result, source)
    with pytest.raises(ReconstructionError, match="LIMIT"):
        compare_pdf(doc, plan, result.model_copy(update={"pdf": b"x" * 10_000_001}), source)
