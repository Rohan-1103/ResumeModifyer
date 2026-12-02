from uuid import UUID

import pytest
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from app.cdm.models import ListBlock, PageBreak, Paragraph
from app.cdm.validation import models_in
from app.parsing.docx import ResourceLimit, extract_docx, safe_xml
from app.parsing.docx_contracts import DOCXParseResult

pytestmark = pytest.mark.unit
IDENTITY = UUID(int=7)


def texts(result):
    assert result.document, result.reasons
    return sorted(n.text for n in models_in(result.document) if isinstance(n, Paragraph))


def test_inherited_styles_and_direct_false(native_docx):
    def build(doc):
        style = doc.styles.add_style("Synthetic", WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = doc.styles["Normal"]
        style.font.bold = True
        style.font.color.rgb = RGBColor(0x12, 0x34, 0x56)
        style.paragraph_format.space_before = Pt(5)
        style.paragraph_format.line_spacing = Pt(14)
        p = doc.add_paragraph(style=style)
        p.add_run("Inherited")
        p.add_run("Direct off").bold = False

    result = extract_docx(native_docx(build), IDENTITY)
    p = next(n for n in models_in(result.document) if isinstance(n, Paragraph))
    styles = result.document.styles
    assert styles[p.runs[0].style_ref].font_weight == 700
    assert styles[p.runs[1].style_ref].font_weight == 400
    assert styles[p.runs[0].style_ref].color == "#123456"
    assert styles[p.style_ref].space_before_pt == 5
    assert styles[p.style_ref].line_height_pt == 14


def test_page_break_and_inline_controls(native_docx):
    def build(doc):
        p = doc.add_paragraph("Before")
        p.runs[0].add_break(WD_BREAK.PAGE)
        p.add_run("After\tTab\nLine")
        p2 = doc.add_paragraph("Next")
        p2.paragraph_format.page_break_before = True

    result = extract_docx(native_docx(build), IDENTITY)
    assert texts(result) == ["After\tTab\nLine", "Before", "Next"]
    assert sum(isinstance(n, PageBreak) for n in models_in(result.document)) == 2


def number_paragraph(doc, text, numid, level=0):
    p = doc.add_paragraph(text)
    props = p._p.get_or_add_pPr()
    num = OxmlElement("w:numPr")
    for tag, val in [("ilvl", level), ("numId", numid)]:
        child = OxmlElement("w:" + tag)
        child.set(qn("w:val"), str(val))
        num.append(child)
    props.append(num)


def test_nested_numbering_starts_and_continuation(native_docx):
    def build(doc):
        root = doc.part.numbering_part.element
        abstract = OxmlElement("w:abstractNum")
        abstract.set(qn("w:abstractNumId"), "99")
        for level, fmt in [(0, "decimal"), (1, "bullet")]:
            lvl = OxmlElement("w:lvl")
            lvl.set(qn("w:ilvl"), str(level))
            for tag, val in [
                ("start", "1"),
                ("numFmt", fmt),
                ("lvlText", "%1." if level == 0 else "•"),
            ]:
                node = OxmlElement("w:" + tag)
                node.set(qn("w:val"), val)
                lvl.append(node)
            abstract.append(lvl)
        root.append(abstract)
        num = OxmlElement("w:num")
        num.set(qn("w:numId"), "99")
        aid = OxmlElement("w:abstractNumId")
        aid.set(qn("w:val"), "99")
        num.append(aid)
        override = OxmlElement("w:lvlOverride")
        override.set(qn("w:ilvl"), "0")
        start = OxmlElement("w:startOverride")
        start.set(qn("w:val"), "5")
        override.append(start)
        num.append(override)
        root.append(num)
        number_paragraph(doc, "One", 99)
        number_paragraph(doc, "Child", 99, 1)
        number_paragraph(doc, "Two", 99)
        doc.add_paragraph("Separator")
        number_paragraph(doc, "Three", 99)

    result = extract_docx(native_docx(build), IDENTITY)
    assert texts(result) == ["Child", "One", "Separator", "Three", "Two"]
    lists = [n for n in models_in(result.document) if isinstance(n, ListBlock)]
    assert sorted(n.start for n in lists if n.ordered) == [5, 7]
    assert any(not n.ordered for n in lists)


def test_unknown_numbering_preserves_text(native_docx):
    result = extract_docx(native_docx(lambda d: number_paragraph(d, "Orphan", 999)), IDENTITY)
    assert result.status == "needs_review" and "UNSUPPORTED_NUMBERING" in result.reasons
    assert texts(result) == ["Orphan"]


def test_hidden_inherited_style(native_docx):
    def build(doc):
        style = doc.styles.add_style("Hidden", WD_STYLE_TYPE.CHARACTER)
        style.font.hidden = True
        p = doc.add_paragraph("Visible")
        p.add_run("SECRET").style = style

    result = extract_docx(native_docx(build), IDENTITY)
    assert texts(result) == ["Visible"] and "HIDDEN_TEXT_EXCLUDED" in result.reasons


def test_theme_font_is_resolved(native_docx, edit_docx):
    def build(doc):
        doc.styles["Normal"].font.name = None
        doc.add_paragraph("Theme")

    source = edit_docx(
        native_docx(build),
        {
            "word/theme/theme1.xml": lambda raw: raw.replace(
                b'typeface="Cambria"', b'typeface="SyntheticMinor"'
            )
        },
    )
    result = extract_docx(source, IDENTITY)
    assert any(s.font_family == "SyntheticMinor" for s in result.document.styles.values())


@pytest.mark.parametrize("feature", ["unknown_alignment", "tabs", "cycle"])
def test_unsupported_style_warns(native_docx, feature):
    def build(doc):
        p = doc.add_paragraph("Keep exact text")
        if feature == "cycle":
            style = doc.styles.add_style("Cycle", WD_STYLE_TYPE.PARAGRAPH)
            style.base_style = style
            p.style = style
        else:
            node = OxmlElement("w:jc" if feature == "unknown_alignment" else "w:tabs")
            if feature == "unknown_alignment":
                node.set(qn("w:val"), "distribute")
            p._p.get_or_add_pPr().append(node)

    result = extract_docx(native_docx(build), IDENTITY)
    assert "UNSUPPORTED_STYLE" in result.reasons and texts(result) == ["Keep exact text"]


def test_unsafe_internal_and_missing_links_keep_text(native_docx):
    def build(doc):
        p = doc.add_paragraph()
        for rid in [None, "missing"]:
            link, r, t = OxmlElement("w:hyperlink"), OxmlElement("w:r"), OxmlElement("w:t")
            if rid:
                link.set(qn("r:id"), rid)
            else:
                link.set(qn("w:anchor"), "target")
            t.text = "Visible"
            r.append(t)
            link.append(r)
            p._p.append(link)

    result = extract_docx(native_docx(build), IDENTITY)
    assert texts(result) == ["VisibleVisible"] and "UNSAFE_LINK" in result.reasons


def test_header_variants_and_inheritance(native_docx):
    def build(doc):
        doc.add_paragraph("Body")
        section = doc.sections[0]
        section.different_first_page_header_footer = True
        doc.settings.odd_and_even_pages_header_footer = True
        section.header.paragraphs[0].text = "Default"
        section.first_page_header.paragraphs[0].text = "First"
        section.even_page_footer.paragraphs[0].text = "Even"
        doc.add_section()
        doc.add_paragraph("Second")

    result = extract_docx(native_docx(build), IDENTITY)
    assert {"Default", "First", "Even"} <= set(texts(result))
    assert all(b.inherited for b in result.native_sections[1].stories)
    assert (
        len([s for s in result.document.sections if s.source_reference.part != "word/document.xml"])
        == 3
    )


def test_drawing_textbox_preserves_visible_text(native_docx):
    def build(doc):
        p = doc.add_paragraph("Body")
        drawing, textbox = OxmlElement("w:pict"), OxmlElement("w:txbxContent")
        p2, r, t = OxmlElement("w:p"), OxmlElement("w:r"), OxmlElement("w:t")
        t.text = "Textbox"
        r.append(t)
        p2.append(r)
        textbox.append(p2)
        drawing.append(textbox)
        p.add_run()._r.append(drawing)

    result = extract_docx(native_docx(build), IDENTITY)
    assert texts(result) == ["Body", "Textbox"]
    assert "UNSUPPORTED_DRAWING" in result.reasons


def test_unsupported_table_falls_back_without_losing_text(native_docx):
    def build(doc):
        table = doc.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Left"
        table.cell(0, 1).text = "Right"
        before = OxmlElement("w:gridBefore")
        before.set(qn("w:val"), "1")
        props = OxmlElement("w:trPr")
        props.append(before)
        table._tbl.tr_lst[0].insert(0, props)

    result = extract_docx(native_docx(build), IDENTITY)
    assert "UNSUPPORTED_TABLE" in result.reasons and texts(result) == ["Left", "Right"]


@pytest.mark.parametrize("tag", ["ins", "del", "sdtContent"])
def test_body_revision_containers(native_docx, edit_docx, tag):
    source = native_docx()

    def change(raw):
        from lxml import etree

        root = etree.fromstring(raw)
        body = root.find(qn("w:body"))
        p = body[0]
        body.remove(p)
        wrapper = OxmlElement("w:" + tag)
        wrapper.append(p)
        body.insert(0, wrapper)
        return etree.tostring(root)

    result = extract_docx(edit_docx(source, {"word/document.xml": change}), IDENTITY)
    assert texts(result) == ([] if tag == "del" else ["Synthetic DOCX resume"])


@pytest.mark.parametrize(
    "payload", [b"<a>" * 66 + b"</a>" * 66, b"<a>" + b"<b/>" * 100_001 + b"</a>"]
)
def test_XML_structure_limits(payload):
    with pytest.raises(ResourceLimit):
        safe_xml(payload)


@pytest.mark.parametrize("payload", [{"status": "parsed"}, {"status": "invalid"}])
def test_result_consistency(payload):
    with pytest.raises(ValueError):
        DOCXParseResult.model_validate(payload)


@pytest.mark.parametrize("part", ["word/header1.xml", "word/styles.xml"])
def test_entity_in_nonbody_part_is_rejected(native_docx, edit_docx, part):
    source = native_docx(
        lambda d: (
            d.add_paragraph("Body"),
            setattr(d.sections[0].header.paragraphs[0], "text", "Header"),
        )
    )
    source = edit_docx(source, {part: b'<!DOCTYPE x [<!ENTITY e "payload">]><x>&e;</x>'})
    assert extract_docx(source, IDENTITY).document is None


@pytest.mark.parametrize("field_form", ["complex", "simple"])
def test_unsafe_field_in_header_rejected(native_docx, field_form):
    def build(doc):
        doc.add_paragraph("Body")
        p = doc.sections[0].header.paragraphs[0]
        if field_form == "simple":
            field = OxmlElement("w:fldSimple")
            field.set(qn("w:instr"), "INCLUDETEXT https://example.invalid/never-fetch")
            p._p.append(field)
            return
        for segment in ["INCLUDE", "TEXT https://example.invalid/never-fetch"]:
            node = OxmlElement("w:instrText")
            node.text = segment
            p.add_run()._r.append(node)

    result = extract_docx(native_docx(build), IDENTITY)
    assert result.status == "rejected" and result.reasons == ("UNSAFE_DOCUMENT",)


def test_style_toggle_and_partial_numbering_properties(native_docx):
    def build(doc):
        base = doc.styles.add_style("BoldParent", WD_STYLE_TYPE.PARAGRAPH)
        base.font.bold = True
        child = doc.styles.add_style("ToggleChild", WD_STYLE_TYPE.PARAGRAPH)
        child.base_style = base
        child.font.bold = True
        doc.add_paragraph("Toggled", style=child)
        style = doc.styles.add_style("NumberingParent", WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = doc.styles["List Number"]
        p = doc.add_paragraph("Inherited number", style=style)
        props, level = OxmlElement("w:numPr"), OxmlElement("w:ilvl")
        level.set(qn("w:val"), "0")
        props.append(level)
        p._p.get_or_add_pPr().append(props)

    result = extract_docx(native_docx(build), IDENTITY)
    p = next(
        n for n in models_in(result.document) if isinstance(n, Paragraph) and n.text == "Toggled"
    )
    assert result.document.styles[p.runs[0].style_ref].font_weight == 400
    assert any(isinstance(n, ListBlock) for n in models_in(result.document))


def test_equal_and_explicit_section_columns(native_docx):
    def build(doc):
        doc.add_paragraph("Columns")
        cols = doc.sections[0]._sectPr.find(qn("w:cols"))
        cols.set(qn("w:num"), "2")
        cols.set(qn("w:equalWidth"), "0")
        for width in ["2000", "3000"]:
            col = OxmlElement("w:col")
            col.set(qn("w:w"), width)
            col.set(qn("w:space"), "400")
            cols.append(col)

    result = extract_docx(native_docx(build), IDENTITY)
    columns = result.document.layout.pages[0].columns
    assert [round(c.bbox.x1 - c.bbox.x0) for c in columns] == [100, 150]
