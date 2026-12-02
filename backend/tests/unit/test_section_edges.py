from pathlib import Path

import pytest

from app.cdm.codec import load_document
from app.cdm.models import (
    BoundingBox,
    ListBlock,
    ListItem,
    Paragraph,
    Section,
    SourceReference,
    Style,
    Table,
    TableCell,
    TableRow,
)
from app.sections.contracts import TextSlice
from app.sections.optional import ClassificationSuggestion, OptionalSectionClassifier
from app.sections.service import identify_sections, validate_analysis

pytestmark = pytest.mark.unit


def test_existing_categories_retained_without_insertion():
    doc = load_document((Path(__file__).parents[1] / "fixtures/cdm/docx.json").read_bytes())
    result = identify_sections(doc)
    assert result.retained_categories == doc.sections[1].categories
    assert result.retained_categories[0].skills == ("Git",)
    assert (
        next(p.status for p in result.presence if p.section_type == "technical_skills") == "present"
    )


def test_protected_context_across_source_pages(section_document):
    doc = section_document([("Experience", True), ("Unchanged role", False)])
    next_section = Section(
        section_id="next_page",
        section_type="unknown",
        original_heading="",
        blocks=(
            Paragraph(
                block_id="next_heading", type="paragraph", text="Skills", style_ref="heading"
            ),
            Paragraph(block_id="next_body", type="paragraph", text="Original continuation"),
        ),
    )
    doc = doc.model_copy(update={"sections": (*doc.sections, next_section)})
    result = identify_sections(doc)
    assert result.sections[-1].section_type == "unknown"
    assert "PROTECTED_CONTEXT" in result.sections[-1].reasons


def test_list_item_named_skills_is_not_heading(section_document):
    doc = section_document([("Experience", True), ("Skills", True), ("Built services", False)])
    head, *content = doc.sections[0].blocks
    listing = ListBlock(
        block_id="list", type="list", items=(ListItem(item_id="item", blocks=tuple(content)),)
    )
    doc = doc.model_copy(
        update={"sections": (doc.sections[0].model_copy(update={"blocks": (head, listing)}),)}
    )
    result = identify_sections(doc)
    assert len(result.sections) == 1 and result.sections[0].section_type == "experience"
    assert result.source_order == ("paragraph_0", "paragraph_1", "paragraph_2")


def test_table_cells_do_not_share_editable_scope(section_document):
    doc = section_document([("Skills", True), ("Python", False), ("Unrelated cell", False)])
    table = Table(
        block_id="table",
        type="table",
        column_widths_pt=(200.0, 200.0),
        rows=(
            TableRow(
                row_id="row",
                cells=(
                    TableCell(cell_id="left", column=0, blocks=doc.sections[0].blocks[:2]),
                    TableCell(cell_id="right", column=1, blocks=doc.sections[0].blocks[2:]),
                ),
            ),
        ),
    )
    doc = doc.model_copy(
        update={"sections": (doc.sections[0].model_copy(update={"blocks": (table,)}),)}
    )
    result = identify_sections(doc)
    assert [s.section_type for s in result.sections] == ["technical_skills", "unknown"]


def test_table_experience_strengthens_protection_across_cells(section_document):
    doc = section_document([("Experience", True), ("Skills", True), ("Protected original", False)])
    table = Table(
        block_id="table",
        type="table",
        column_widths_pt=(200.0, 200.0),
        rows=(
            TableRow(
                row_id="row",
                cells=(
                    TableCell(cell_id="left", column=0, blocks=doc.sections[0].blocks[:1]),
                    TableCell(cell_id="right", column=1, blocks=doc.sections[0].blocks[1:]),
                ),
            ),
        ),
    )
    doc = doc.model_copy(
        update={"sections": (doc.sections[0].model_copy(update={"blocks": (table,)}),)}
    )
    result = identify_sections(doc)
    assert result.sections[-1].section_type == "unknown"
    assert "PROTECTED_CONTEXT" in result.sections[-1].reasons


def test_header_and_footer_excluded(section_document):
    doc = section_document([("Skills", True), ("Original header", False)], "header")
    assert identify_sections(doc).sections[0].section_type == "header"
    data = doc.model_dump(mode="json")
    data["source_format"] = "docx"
    data["layout"]["page_count_verified"] = False
    data["warnings"].append({"code": "DOCX_PAGE_COUNT_UNVERIFIED"})
    data["sections"][0].update(
        section_type="unknown", source_reference={"part": "word/footer1.xml"}
    )
    footer = load_document(data)
    assert identify_sections(footer).sections[0].section_type == "unknown"
    assert not identify_sections(footer).classification_requests


def test_position_and_low_confidence_force_review(section_document):
    doc = section_document([("Summary", True), ("Original summary", False)])
    head = (
        doc.sections[0]
        .blocks[0]
        .model_copy(
            update={
                "source_reference": SourceReference(
                    page=1, bbox=BoundingBox(x0=30.0, y0=1.0, x1=150.0, y1=12.0)
                )
            }
        )
    )
    doc = doc.model_copy(
        update={
            "sections": (
                doc.sections[0].model_copy(update={"blocks": (head, doc.sections[0].blocks[1])}),
            )
        }
    )
    result = identify_sections(doc)
    assert result.sections[0].section_type == "unknown"
    assert "POSITION_REVIEW" in result.sections[0].reasons
    low = doc.model_copy(update={"extraction_confidence": 0.2})
    assert all("UNVERIFIED_SOURCE" in s.reasons for s in identify_sections(low).sections)


def test_typographic_only_and_link_headings(section_document):
    from app.cdm.models import Link, TextRun

    doc = section_document(
        [("Professional Journey", False), ("Long body text describing work", False)]
    )
    styles = dict(doc.styles)
    styles["large"] = Style(font_family="Arial", font_size_pt=22.0)
    big = doc.sections[0].blocks[0].model_copy(update={"style_ref": "large"})
    doc = doc.model_copy(
        update={
            "styles": styles,
            "sections": (
                doc.sections[0].model_copy(update={"blocks": (big, doc.sections[0].blocks[1])}),
            ),
        }
    )
    assert "UNKNOWN_HEADING" in identify_sections(doc).sections[0].reasons
    linked = Paragraph(
        block_id="linked",
        type="paragraph",
        runs=(TextRun(run_id="run", text="Skills", link=Link(url="https://example.invalid")),),
    )
    doc = doc.model_copy(
        update={"sections": (doc.sections[0].model_copy(update={"blocks": (linked,)}),)}
    )
    assert identify_sections(doc).sections[0].section_type == "unknown"


@pytest.mark.parametrize("case", ["coverage", "heading", "review", "category", "request"])
def test_analysis_references_reject_forgery(section_document, case):
    doc = section_document([("Skills", True), ("Tools: Git", False)])
    result = identify_sections(doc)
    payload = result.model_dump(mode="json")
    if case == "coverage":
        payload["sections"][0]["member_ids"].append("missing")
    elif case == "heading":
        payload["sections"][0]["heading_block_id"] = "missing"
    elif case == "review":
        payload["sections"][0]["requires_review"] = True
    elif case == "category":
        payload["sections"][0]["categories"][0]["values"][0]["block_id"] = "missing"
    else:
        payload["classification_requests"] = [
            {
                "request_id": "request",
                "section_id": "missing",
                "heading_block_id": "paragraph_0",
                "allowed_types": ["unknown"],
                "reasons": ["UNKNOWN_HEADING"],
                "source_digest": result.document_digest,
                "revision": 1,
            }
        ]
    with pytest.raises(ValueError):
        type(result).model_validate(payload)


@pytest.mark.parametrize("start,end,text", [(2, 1, "a"), (0, 3, "a")])
def test_invalid_text_slice(start, end, text):
    with pytest.raises(ValueError):
        TextSlice(block_id="paragraph", start=start, end=end, text=text)


def test_optional_protocol_is_disconnected_and_cannot_grant_edits(section_document):
    doc = section_document([("Summary and Skills", True), ("Body", False)])
    request = identify_sections(doc).classification_requests[0]
    suggestion = ClassificationSuggestion(
        request_id=request.request_id,
        section_id=request.section_id,
        source_digest=request.source_digest,
        revision=request.revision,
        proposed_type="technical_skills",
    )
    assert suggestion.proposed_type == "technical_skills"
    assert (
        "approved" not in suggestion.model_dump()
        and "content_protected" not in suggestion.model_dump()
    )
    with pytest.raises(TypeError):
        OptionalSectionClassifier()
    assert identify_sections(doc).sections[0].section_type == "unknown"
    validate_analysis(doc, identify_sections(doc))


def test_experience_in_initial_table_protects_following_body(section_document):
    doc = section_document(
        [("Experience", True), ("Skills", True), ("Protected continuation", False)]
    )
    table = Table(
        block_id="table",
        type="table",
        column_widths_pt=(400.0,),
        rows=(
            TableRow(
                row_id="row",
                cells=(TableCell(cell_id="cell", column=0, blocks=doc.sections[0].blocks[:1]),),
            ),
        ),
    )
    doc = doc.model_copy(
        update={
            "sections": (
                doc.sections[0].model_copy(update={"blocks": (table, *doc.sections[0].blocks[1:])}),
            )
        }
    )
    result = identify_sections(doc)
    assert not any(s.section_type == "technical_skills" for s in result.sections)
    assert "PROTECTED_CONTEXT" in result.sections[-1].reasons


@pytest.mark.parametrize("history", ["Engineer Jan 2021 – Feb 2024", "Engineer 03/2021 - 04/2024"])
def test_month_date_ranges_and_following_heading_require_review(section_document, history):
    doc = section_document(
        [("Summary", True), (history, False), ("Skills", True), ("Original job text", False)]
    )
    result = identify_sections(doc)
    assert result.sections[0].section_type == "unknown"
    assert "EXPERIENCE_EVIDENCE" in result.sections[0].reasons
    assert result.sections[1].section_type == "unknown"
    assert "PROTECTED_CONTEXT" in result.sections[1].reasons


def test_same_revision_source_changes_invalidate_analysis(section_document):
    from app.sections.service import SectionAnalysisConflict

    doc = section_document([("Skills", True), ("Python", False)])
    result = identify_sections(doc)
    revised = doc.sections[0].blocks[1].model_copy(update={"text": "Changed source"})
    changed = doc.model_copy(
        update={
            "sections": (
                doc.sections[0].model_copy(update={"blocks": (doc.sections[0].blocks[0], revised)}),
            )
        }
    )
    with pytest.raises(SectionAnalysisConflict):
        validate_analysis(changed, result)


def test_annotation_budget_is_explicit(section_document):
    doc = section_document([("Skills", False)] * 501)
    with pytest.raises(ValueError, match="SECTION_ANALYSIS_LIMIT"):
        identify_sections(doc)


def test_delimiter_heavy_category_cannot_expand_without_bound(section_document):
    doc = section_document([("Skills", True), ("Tools: " + ",".join(["x"] * 2001), False)])
    with pytest.raises(ValueError, match="SECTION_ANALYSIS_LIMIT"):
        identify_sections(doc)
