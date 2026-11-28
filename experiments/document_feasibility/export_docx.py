"""Native editable OOXML export, preserving DOCX source layout when available."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from .extract_docx import extract_docx
from .models import CDM, DocumentError
from .validation import validate_source


def export_docx(document: CDM, path: Path) -> dict:
    if path.resolve() == Path(document.source).resolve():
        raise DocumentError("IMMUTABLE_SOURCE")
    validate_source(document)
    if document.source_format == "docx":
        source = Path(document.source)
        if sha256(source.read_bytes()).hexdigest() != document.source_hash:
            raise DocumentError("SOURCE_HASH_MISMATCH")
        doc = Document(str(source))
        original = extract_docx(source).require()
        old = {b.id: b for b in original.blocks}
        for block in document.blocks:
            if block.text == old[block.id].text:
                continue
            parts = block.anchor.split(":")
            node = doc.element.body[int(parts[1])]
            if parts[0] == "t":
                from docx.table import Table

                paragraph = (
                    Table(node, doc).cell(int(parts[2]), int(parts[3])).paragraphs[int(parts[4])]
                )
            else:
                from docx.text.paragraph import Paragraph

                paragraph = Paragraph(node, doc)
            # Changed paragraphs are single-style in this experiment's supported boundary.
            if paragraph.runs:
                paragraph.runs[0].text = block.text
                for run in paragraph.runs[1:]:
                    run.text = ""
            else:
                paragraph.add_run(block.text)
    else:
        doc = Document()
        section = doc.sections[0]
        page = document.pages[0]
        section.page_width, section.page_height = Pt(page.width), Pt(page.height)
        section.top_margin = section.bottom_margin = Pt(0)
        section.left_margin = section.right_margin = Pt(0)
        current_page = 0
        for block in document.blocks:
            if block.page != current_page:
                doc.add_page_break()
                current_page = block.page
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.line_spacing = Pt(block.size * 1.2)
            frame = OxmlElement("w:framePr")
            for key, value in {
                "x": str(round(block.x * 20)),
                "y": str(round(block.y * 20)),
                "w": str(round(max(block.width + 8, 150) * 20)),
                "hAnchor": "page",
                "vAnchor": "page",
                "wrap": "notBeside",
            }.items():
                frame.set(qn(f"w:{key}"), value)
            paragraph._p.get_or_add_pPr().append(frame)
            run = paragraph.add_run(block.text)
            run.font.name, run.font.size, run.bold = "Arial", Pt(block.size), block.bold
            run.font.color.rgb = RGBColor.from_string(block.color)
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent, prefix="u00-docx-") as temp:
        pending = Path(temp) / "pending.docx"
        doc.save(str(pending))
        reopened = Document(str(pending))
        actual = []
        for node in reopened.element.body:
            actual.extend(node.xpath(".//w:t/text()"))
        from .export_pdf import normalized

        if normalized(actual) != normalized(document.text):
            raise DocumentError("EXPORT_DOCX_TEXT_MISMATCH")
        pending.replace(path)
    return {
        "path": str(path.resolve()),
        "text_valid": True,
        "editable": True,
        "working_hash": document.digest,
        "revision": document.revision,
        "visual_fidelity": "requires_real_renderer",
    }
