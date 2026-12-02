from uuid import uuid4

import pymupdf
import pytest

from app.cdm.baseline import protected_digest
from app.cdm.codec import dump_document
from app.parsing.docx import extract_docx
from app.parsing.pdf import extract_pdf
from app.parsing.service import parse_pdf_with_ocr
from app.sections.service import identify_sections, validate_analysis

pytestmark = pytest.mark.integration


def assert_read_only_analysis(document):
    before, protected = dump_document(document), protected_digest(document)
    result = identify_sections(document)
    validate_analysis(document, result)
    assert dump_document(document) == before and protected_digest(document) == protected
    assert all(s.content_protected for s in result.sections)
    assert not result.grants_edit_permission
    return result


def test_real_pdf_section_boundaries():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        for text, y, font in [
            ("Career Objective", 50, "hebo"),
            ("Software engineer", 80, "helv"),
            ("Technical Skills", 120, "hebo"),
            ("Languages: Python, SQL", 150, "helv"),
            ("Employment History", 190, "hebo"),
            ("Engineer 2020-2024", 220, "helv"),
        ]:
            page.insert_text((40, y), text, fontname=font, fontsize=12)
        source = pdf.tobytes()
    result = assert_read_only_analysis(extract_pdf(source, uuid4()).document)
    assert [s.section_type for s in result.sections] == [
        "professional_summary",
        "technical_skills",
        "experience",
    ]
    assert result.sections[1].categories[0].values[0].text == "Python"
    assert result.sections[0].source_reference.page == 1


def test_real_docx_table_header_footer_and_nested_context(native_docx):
    def build(doc):
        doc.sections[0].header.paragraphs[0].text = "Skills"
        table = doc.add_table(rows=1, cols=1)
        cell = table.cell(0, 0)
        cell.paragraphs[0].text = "Technical Skills"
        cell.add_paragraph("Tools: Git, CI/CD")
        doc.add_paragraph("Employment History")
        doc.add_paragraph("Original job 2019-2024")

    parsed = extract_docx(native_docx(build), uuid4())
    result = assert_read_only_analysis(parsed.document)
    skill = next(s for s in result.sections if s.section_type == "technical_skills")
    assert [v.text for v in skill.categories[0].values] == ["Git", "CI/CD"]
    assert skill.source_reference.part == "word/document.xml"
    assert any(s.section_type == "header" for s in result.sections)


@pytest.mark.asyncio
async def test_real_ocr_candidate_never_unlocked(scanned_pdf, ocr_limits, tmp_path):
    parsed = await parse_pdf_with_ocr(scanned_pdf(), uuid4(), tmp_path, ocr_limits)
    assert parsed.candidate is not None and parsed.document is None
    result = assert_read_only_analysis(parsed.candidate)
    assert all(s.requires_review for s in result.sections)
    assert all("UNVERIFIED_SOURCE" in s.reasons for s in result.sections)
    assert list(tmp_path.iterdir()) == []
