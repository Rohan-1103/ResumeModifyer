from hashlib import sha256
from io import BytesIO
from uuid import UUID
from zipfile import ZipFile

import pytest
from docx.enum.section import WD_SECTION_START
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches
from lxml import etree

from app.cdm.codec import dump_document, load_document
from app.cdm.models import ListBlock, Paragraph, Table, TextRun
from app.cdm.validation import models_in
from app.parsing.docx import extract_docx
from app.parsing.docx_contracts import DOCXLimits

pytestmark = pytest.mark.unit
IDENTITY = UUID(int=7)


def paragraphs(result):
    assert result.document, result.reasons
    return [n for n in models_in(result.document) if isinstance(n, Paragraph)]


def all_text(result):
    return sorted(p.text for p in paragraphs(result))


def test_U07_T01_basic_and_traceable_locations(native_docx):
    def build(doc):
        doc.add_paragraph("Café 中文  résumé\tSQL")
        doc.add_paragraph("")
        doc.add_paragraph("Experience remains unchanged.")

    source = native_docx(build)
    result = extract_docx(source, IDENTITY)
    assert result.status == "parsed"
    assert all_text(result) == sorted(
        ["Café 中文  résumé\tSQL", "", "Experience remains unchanged."]
    )
    doc = result.document
    assert doc.source_sha256 == sha256(source).hexdigest() and doc.revision == 1
    assert doc.document_id == IDENTITY and not doc.layout.page_count_verified
    assert all(s.content_protected for s in doc.sections)
    assert [p.text for p in doc.sections[0].blocks] == [
        "Café 中文  résumé\tSQL",
        "",
        "Experience remains unchanged.",
    ]
    assert load_document(dump_document(doc)) == doc
    assert dump_document(extract_docx(source, IDENTITY).document) == dump_document(doc)
    with ZipFile(BytesIO(source)) as archive:
        for model in models_in(doc):
            ref = getattr(model, "source_reference", None)
            if ref is None:
                continue
            assert ref.page is None and ref.bbox is None
            node = etree.fromstring(archive.read(ref.part))
            for index in ref.node_path:
                node = [n for n in node if isinstance(n.tag, str)][index]
            if isinstance(model, TextRun):
                assert node.tag == qn("w:r")


def test_U07_T02_mixed_formatting(native_docx):
    def build(doc):
        p = doc.add_paragraph()
        p.add_run("Bold ").bold = True
        p.add_run("Italic ").italic = True
        p.add_run("Underline").underline = True

    result = extract_docx(native_docx(build), IDENTITY)
    p = paragraphs(result)[0]
    assert p.text == "Bold Italic Underline" and len(p.runs) == 3
    styles = result.document.styles
    by_text = {r.text: styles[r.style_ref] for r in p.runs}
    assert by_text["Bold "].font_weight == 700
    assert by_text["Italic "].italic and by_text["Underline"].underline
    assert all(s.font_family == "Arial" and s.font_size_pt == 11 for s in by_text.values())


def test_U07_T03_tables_nested_and_spans(native_docx):
    def build(doc):
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "Top"
        table.cell(0, 0).merge(table.cell(1, 0))
        table.cell(0, 1).text = "Right"
        table.cell(1, 1).add_table(rows=1, cols=1).cell(0, 0).text = "Nested"

    result = extract_docx(native_docx(build), IDENTITY)
    tables = [n for n in models_in(result.document) if isinstance(n, Table)]
    assert len(tables) == 2
    outer = next(t for t in tables if len(t.rows) == 2)
    assert outer.rows[0].cells[0].row_span == 2
    assert [c.column for c in outer.rows[1].cells] == [1]
    assert "Top" in all_text(result) and "Nested" in all_text(result)


def test_U07_T04_lists(native_docx):
    def build(doc):
        doc.add_paragraph("First", style="List Number")
        doc.add_paragraph("Second", style="List Number")
        doc.add_paragraph("Bullet", style="List Bullet")

    result = extract_docx(native_docx(build), IDENTITY)
    lists = [n for n in models_in(result.document) if isinstance(n, ListBlock)]
    assert sorted((b.ordered, len(b.items), b.start) for b in lists) == [
        (False, 1, 1),
        (True, 2, 1),
    ]
    assert {n.format for n in result.numbering} == {"decimal", "bullet"}


def test_U07_T05_headers_and_footers(native_docx):
    def build(doc):
        doc.add_paragraph("Body")
        doc.sections[0].header.paragraphs[0].text = "Header"
        doc.sections[0].footer.paragraphs[0].text = "Footer"

    result = extract_docx(native_docx(build), IDENTITY)
    assert all_text(result) == ["Body", "Footer", "Header"]
    assert {b.kind for b in result.native_sections[0].stories} == {"header", "footer"}
    assert {p.source_reference.part for p in paragraphs(result)} == {
        "word/document.xml",
        "word/header1.xml",
        "word/footer1.xml",
    }


def test_U07_T06_multiple_native_sections(native_docx):
    def build(doc):
        doc.add_paragraph("First")
        section = doc.add_section(WD_SECTION_START.CONTINUOUS)
        section.page_width = Inches(7)
        section.left_margin = Inches(1)
        doc.add_paragraph("Second")

    result = extract_docx(native_docx(build), IDENTITY)
    assert len(result.native_sections) == len(result.document.layout.pages) == 2
    assert result.document.layout.pages[1].width_pt == 504
    assert result.native_sections[1].break_kind == "continuous"
    assert not result.document.layout.page_count_verified


def test_U07_T07_safe_hyperlink(native_docx):
    def build(doc):
        p = doc.add_paragraph("Visit ")
        link = OxmlElement("w:hyperlink")
        rid = doc.part.relate_to(
            "https://example.invalid/never-fetch",
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
            True,
        )
        link.set(qn("r:id"), rid)
        r, t = OxmlElement("w:r"), OxmlElement("w:t")
        t.text = "example"
        r.append(t)
        link.append(r)
        p._p.append(link)

    result = extract_docx(native_docx(build), IDENTITY)
    p = paragraphs(result)[0]
    assert p.text == "Visit example"
    assert p.runs[-1].link.url == "https://example.invalid/never-fetch"


def test_U07_T08_hidden_deleted_and_inserted(native_docx):
    def build(doc):
        p = doc.add_paragraph("Visible ")
        p.add_run("HIDDEN").font.hidden = True
        for tag, text in [("del", "DELETED"), ("moveFrom", "MOVED"), ("ins", "INSERTED")]:
            wrapper, run, node = OxmlElement(f"w:{tag}"), OxmlElement("w:r"), OxmlElement("w:t")
            node.text = text
            run.append(node)
            wrapper.append(run)
            p._p.append(wrapper)

    result = extract_docx(native_docx(build), IDENTITY)
    assert all_text(result) == ["Visible INSERTED"]
    assert {"HIDDEN_TEXT_EXCLUDED", "REVISION_TEXT_EXCLUDED"} <= set(result.reasons)


def test_U07_T09_XML_entities_rejected(native_docx, edit_docx):
    source = edit_docx(
        native_docx(),
        {
            "word/document.xml": b'<!DOCTYPE doc [<!ENTITY steal SYSTEM "file:///C:/private">]><doc>&steal;</doc>'
        },
    )
    result = extract_docx(source, IDENTITY)
    assert result.document is None and result.status in {"invalid", "rejected"}


def test_U07_T10_external_document_never_fetched(native_docx):
    def build(doc):
        doc.add_paragraph("Safe text")
        doc.part.relate_to(
            "https://example.invalid/private-document",
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/aFChunk",
            True,
        )

    result = extract_docx(native_docx(build), IDENTITY)
    assert result.status == "rejected" and result.reasons == ("UNSAFE_DOCUMENT",)


def test_U07_T11_drawing_warns(native_docx):
    def build(doc):
        p = doc.add_paragraph("Visible")
        p.add_run()._r.append(OxmlElement("w:drawing"))

    result = extract_docx(native_docx(build), IDENTITY)
    assert result.status == "needs_review" and "UNSUPPORTED_DRAWING" in result.reasons
    assert all_text(result) == ["Visible"]


@pytest.mark.parametrize("source", [b"", b"not-docx", b"PK\x03\x04broken"])
def test_malformed_docx_sanitized(source):
    result = extract_docx(source, IDENTITY)
    assert result.status == "invalid" and result.reasons == ("INVALID_DOCX",)


@pytest.mark.parametrize(
    "limits",
    [
        DOCXLimits(max_bytes=10),
        DOCXLimits(max_entries=1),
        DOCXLimits(max_characters=2),
        DOCXLimits(max_lines=1),
        DOCXLimits(max_expanded_bytes=100),
    ],
)
def test_docx_limits(native_docx, limits):
    result = extract_docx(
        native_docx(lambda d: [d.add_paragraph("Text"), d.add_paragraph("More")]), IDENTITY, limits
    )
    assert result.status == "rejected" and result.document is None
