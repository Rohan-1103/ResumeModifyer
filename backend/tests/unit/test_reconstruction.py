import pytest

from app.cdm.codec import dump_document
from app.cdm.models import (
    DocumentWarning,
    ListBlock,
    ListItem,
    Style,
    Table,
    TableCell,
    TableRow,
)
from app.reconstruction.html import logical_text, to_html
from app.reconstruction.service import ReconstructionError, build_layout, validate_layout

pytestmark = pytest.mark.unit


def test_U10_T01_T05_T10_single_column_margins_exact_text(layout_document):
    doc = layout_document()
    before = dump_document(doc)
    plan = build_layout(doc)
    assert plan.status == "candidate" and len(plan.pages) == 1
    assert plan.pages[0].metadata.margins_pt.left == 40.0
    assert logical_text(plan.pages[0].blocks) == ("Skills", "Python", "Experience")
    assert [p.bounds.x0 for p in plan.pages[0].placements] == [40.0] * 3
    assert plan.pages[0].blocks == doc.sections[0].blocks
    assert dump_document(doc) == before and not plan.grants_edit_permission
    validate_layout(doc, plan)


def test_U10_T02_two_columns(layout_document):
    doc = layout_document(columns=2)
    plan = build_layout(doc)
    assert [p.column_id for p in plan.pages[0].placements] == ["col_0", "col_1", "col_1"]
    assert len(plan.pages[0].metadata.columns) == 2
    assert "left:340.0pt" in to_html(doc, plan)


def test_U10_T03_table_rows_and_cells(layout_document):
    doc = layout_document(source_format="docx", texts=("Left", "Right"))
    table = Table(
        block_id="table",
        type="table",
        column_widths_pt=(200.0, 200.0),
        rows=(
            TableRow(
                row_id="row",
                cells=tuple(
                    TableCell(cell_id=f"cell_{i}", column=i, blocks=(b,))
                    for i, b in enumerate(doc.sections[0].blocks)
                ),
            ),
        ),
    )
    doc = doc.model_copy(
        update={"sections": (doc.sections[0].model_copy(update={"blocks": (table,)}),)}
    )
    plan = build_layout(doc)
    assert plan.pages[0].blocks == (table,)
    assert plan.status == "needs_review" and "TABLE_APPEARANCE_UNVERIFIED" in plan.reasons
    assert logical_text(plan.pages[0].blocks) == ("Left", "Right")
    html = to_html(doc, plan)
    assert html.count("<td ") == 2 and '<tr data-row-id="row">' in html


def test_U10_T04_font_fallback_is_safe_and_disclosed(layout_document):
    doc = layout_document()
    doc = doc.model_copy(
        update={
            "styles": {
                **doc.styles,
                "body": Style(font_family="Bad';url(https://evil.test)", font_size_pt=None),
            },
            "warnings": (DocumentWarning(code="FONT_UNAVAILABLE"),),
        }
    )
    plan = build_layout(doc)
    assert plan.styles[0].family == "Arial" and plan.styles[0].size_pt == 11.0
    assert "FONT_FALLBACK" in plan.reasons and plan.status == "needs_review"
    assert "evil.test" not in to_html(doc, plan)


def test_U10_T06_bullet_indentation(layout_document):
    doc = layout_document(source_format="docx", texts=("Exact bullet text",))
    block = ListBlock(
        block_id="list",
        type="list",
        items=(ListItem(item_id="item", blocks=doc.sections[0].blocks),),
    )
    style = doc.styles["body"].model_copy(
        update={"indent_left_pt": 18.0, "first_line_indent_pt": -9.0}
    )
    doc = doc.model_copy(
        update={
            "styles": {**doc.styles, "body": style},
            "sections": (doc.sections[0].model_copy(update={"blocks": (block,)}),),
        }
    )
    plan = build_layout(doc)
    html = to_html(doc, plan)
    assert '<ul data-id="list">' in html and "text-indent:-9.0pt" in html
    assert "0.0pt 18.0pt" in html and "NUMBERING_UNVERIFIED" in plan.reasons
    assert logical_text((block,)) == ("Exact bullet text",)


def test_U10_T08_missing_or_forged_blocks_fail(layout_document):
    doc = layout_document()
    plan = build_layout(doc)
    page = plan.pages[0].model_copy(update={"blocks": plan.pages[0].blocks[:-1]})
    forged = plan.model_copy(update={"pages": (page,)})
    with pytest.raises(ReconstructionError, match="STALE_OR_INVALID"):
        to_html(doc, forged)
    with pytest.raises(ReconstructionError):
        validate_layout(doc.model_copy(update={"revision": 2}), plan)


def test_U10_T09_unsupported_never_generic(layout_document):
    doc = layout_document().model_copy(
        update={
            "layout_status": "unsupported",
            "warnings": (DocumentWarning(code="UNSUPPORTED_LAYOUT"),),
        }
    )
    plan = build_layout(doc)
    assert plan.status == "blocked" and plan.pages == () and plan.confidence == 0
    with pytest.raises(ReconstructionError, match="BLOCKED"):
        to_html(doc, plan)


def test_html_injection_is_inert_and_source_unchanged(layout_document):
    text = '<script>alert(1)</script><img src="https://evil.test">'
    doc = layout_document(texts=(text,))
    plan = build_layout(doc)
    html = to_html(doc, plan)
    assert "<script>" not in html and "<img " not in html
    assert "&lt;script&gt;" in html and "default-src" in html
    assert logical_text(plan.pages[0].blocks) == (text,)
