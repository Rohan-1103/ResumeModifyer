"""Conservative paragraph/table OOXML extraction, preserving native source anchors."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from lxml import etree

from .models import (
    CDM,
    DEFAULT_LIMITS,
    Block,
    DocumentError,
    Extraction,
    Limits,
    Page,
    classify,
    read_source,
)


def validate_archive(data: bytes, limits: Limits) -> None:
    with ZipFile(BytesIO(data)) as package:
        entries = package.infolist()
        if (
            len(entries) > limits.zip_entries
            or sum(i.file_size for i in entries) > limits.expanded_bytes
        ):
            raise DocumentError("LIMIT_EXCEEDED: archive expansion")
        if len({i.filename for i in entries}) != len(entries):
            raise DocumentError("INVALID_DOCUMENT: duplicate archive members")
        if any(i.file_size > max(i.compress_size, 1) * limits.expansion_ratio for i in entries):
            raise DocumentError("LIMIT_EXCEEDED: compression ratio")
        for item in entries:
            if item.filename.endswith((".xml", ".rels")):
                xml = package.read(item)
                root = etree.fromstring(
                    xml,
                    parser=etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False),
                )
                if root.getroottree().docinfo.doctype:
                    raise DocumentError("INVALID_DOCUMENT: XML entities forbidden")
        if "word/document.xml" not in package.namelist():
            raise DocumentError("INVALID_DOCUMENT: missing OOXML document")


def extract_docx(path: Path, limits: Limits = DEFAULT_LIMITS) -> Extraction:
    try:
        data = read_source(path, limits)
        if not data.startswith(b"PK\x03\x04"):
            return Extraction("invalid", ("INVALID_DOCUMENT: DOCX signature",))
        validate_archive(data, limits)
        doc = Document(BytesIO(data))
        reasons: set[str] = set()
        if len(doc.sections) != 1:
            reasons.add("UNSUPPORTED_SECTION_LAYOUT")
        section = doc.sections[0]
        if section.page_width is None or section.page_height is None:
            raise DocumentError("INVALID_DOCUMENT: missing page dimensions")
        width, height = section.page_width.pt, section.page_height.pt
        margins = tuple(
            getattr(section, f"{name}_margin").pt for name in ("top", "right", "bottom", "left")
        )
        if doc.element.xpath("//w:drawing | //w:pict | //w:hyperlink | //w:altChunk"):
            reasons.add("UNSUPPORTED_GRAPHICS_OR_LINK")
        if doc.element.xpath("//w:tbl//w:tbl | //w:gridSpan | //w:vMerge"):
            reasons.add("UNSUPPORTED_TABLE")
        if doc.element.xpath('//w:cols[@w:num != "1"] | //w:framePr'):
            reasons.add("UNSUPPORTED_SECTION_LAYOUT")
        if any(s.header.paragraphs[0].text or s.footer.paragraphs[0].text for s in doc.sections):
            reasons.add("UNSUPPORTED_HEADER_FOOTER")
        blocks: list[Block] = []
        page, y = 0, margins[0]
        for body_index, node in enumerate(doc.element.body):
            if node.tag == qn("w:p"):
                paragraphs = [
                    (
                        Paragraph(node, doc),
                        f"p:{body_index}",
                        margins[3],
                        width - margins[1] - margins[3],
                    )
                ]
            elif node.tag == qn("w:tbl"):
                table = Table(node, doc)
                paragraphs = []
                for ri, row in enumerate(table.rows):
                    x = margins[3]
                    for ci, cell in enumerate(row.cells):
                        for pi, para in enumerate(cell.paragraphs):
                            paragraphs.append(
                                (para, f"t:{body_index}:{ri}:{ci}:{pi}", x, cell.width.pt)
                            )
                        x += cell.width.pt
                # Position is explicitly approximate until real-render geometry comparison.
            else:
                continue
            for para, anchor, x, block_width in paragraphs:
                if para._p.xpath('.//w:br[@w:type="page"]'):
                    page += 1
                    y = margins[0]
                if not para.text.strip():
                    continue
                runs = [run for run in para.runs if run.text]
                run = runs[0] if runs else None
                size = run.font.size.pt if run and run.font.size else 11
                font = run.font.name if run and run.font.name else "Arial"
                if run is not None and any(
                    (r.font.name, r.font.size, r.bold, r.italic)
                    != (run.font.name, run.font.size, run.bold, run.italic)
                    for r in runs[1:]
                ):
                    reasons.add("UNSUPPORTED_INLINE_STYLES")
                if font != "Arial":
                    reasons.add("FONT_SUBSTITUTION")
                blocks.append(
                    Block(
                        f"b{len(blocks):04}",
                        para.text,
                        "unknown",
                        page,
                        x,
                        y,
                        block_width,
                        size * 1.25,
                        font,
                        size,
                        bool(run and run.bold),
                        anchor=anchor,
                    )
                )
                y += size * 1.25 + 6
        if page + 1 > limits.pages:
            reasons.add("LIMIT_EXCEEDED: page count")
        if not blocks:
            reasons.add("EMPTY_DOCUMENT")
        document = CDM(
            str(path.resolve()),
            sha256(data).hexdigest(),
            "docx",
            tuple(Page(width, height, margins=margins) for _ in range(page + 1)),
            classify(blocks),
            warnings=("DOCX_GEOMETRY_ESTIMATED",),
        )
        return Extraction(
            "unsupported" if reasons else "supported", tuple(sorted(reasons)), document
        )
    except (ValueError, RuntimeError, OSError, BadZipFile, KeyError, etree.XMLSyntaxError) as exc:
        return Extraction("invalid", (f"INVALID_DOCUMENT: {exc}",))
