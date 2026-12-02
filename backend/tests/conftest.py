from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def section_document():
    def make(entries, section_type="unknown"):
        import json
        from pathlib import Path

        from app.cdm.models import Document

        data = json.loads(
            (Path(__file__).parent / "fixtures/cdm/pdf.json").read_text(encoding="utf-8")
        )
        data["styles"] = {
            "body": {"font_family": "Arial", "font_size_pt": 11.0},
            "heading": {"font_family": "Arial", "font_size_pt": 16.0, "font_weight": 700},
        }
        blocks = [
            {
                "type": "paragraph",
                "block_id": f"paragraph_{i}",
                "text": text,
                "style_ref": "heading" if bold else "body",
            }
            for i, (text, bold) in enumerate(entries)
        ]
        data.update(
            sections=[
                {
                    "section_id": "body_section",
                    "section_type": section_type,
                    "original_heading": "",
                    "blocks": blocks,
                }
            ],
            evidence=[],
            assets=[],
            protection={"policy_version": "1.0", "additional_locked_section_ids": []},
        )
        return Document.model_validate(data)

    return make


@pytest.fixture
def ocr_limits():
    import os
    from pathlib import Path

    from app.parsing.ocr_contracts import OCRLimits

    configured = os.environ.get("TEST_OCR_TESSDATA_PATH")
    if not configured:
        pytest.fail("TEST_OCR_TESSDATA_PATH must point to checksum-pinned English OCR test data")
    return OCRLimits(tessdata_path=Path(configured).resolve())


@pytest.fixture
def scanned_pdf():
    def make(kinds=("scan",), rotate=0, faint=False):
        import pymupdf

        with pymupdf.open() as result:
            for kind in kinds:
                with pymupdf.open() as source:
                    page = source.new_page(width=420, height=600)
                    if kind != "blank":
                        for i, text in enumerate(
                            [
                                "SYNTHETIC RESUME",
                                "Python SQL Engineering",
                                "Experience Example Company",
                            ]
                        ):
                            page.insert_text(
                                (35, 70 + i * 45),
                                text,
                                fontsize=17,
                                color=(0.98, 0.98, 0.98) if faint else (0, 0, 0),
                            )
                    if kind == "native":
                        result.insert_pdf(source)
                    else:
                        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                        target = result.new_page(width=420, height=600)
                        target.insert_image(target.rect, stream=pixmap.tobytes("png"))
                        target.set_rotation(rotate)
            return result.tobytes(deflate=True)

    return make


@pytest.fixture
def native_docx():
    def make(build=None):
        from docx import Document
        from docx.shared import Pt

        document = Document()
        document.styles["Normal"].font.name = "Arial"
        document.styles["Normal"].font.size = Pt(11)
        if build:
            build(document)
        else:
            document.add_paragraph("Synthetic DOCX resume")
        stream = BytesIO()
        document.save(stream)
        return stream.getvalue()

    return make


@pytest.fixture
def edit_docx():
    def edit(content, replacements):
        with ZipFile(BytesIO(content)) as archive:
            members = {name: archive.read(name) for name in archive.namelist()}
        for name, change in replacements.items():
            members[name] = change(members[name]) if callable(change) else change
        output = BytesIO()
        with ZipFile(output, "w", ZIP_DEFLATED) as archive:
            for name, value in members.items():
                archive.writestr(name, value)
        return output.getvalue()

    return edit


@pytest.fixture
def settings(monkeypatch):
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    return Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://fixture:private-db-password@127.0.0.1:1/fixture",
        app_env="test",
    )


@pytest.fixture
def app(settings):
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_pdf():
    def make(pages=1, blank=False, encrypted=False, active=False):
        import pymupdf

        with pymupdf.open() as document:
            for _ in range(pages):
                page = document.new_page()
                if not blank:
                    page.insert_text((40, 50), "Synthetic Resume - Engineering Skills")
            if active:
                document.embfile_add("unsafe.txt", b"synthetic attachment")
            if encrypted:
                return document.tobytes(
                    encryption=pymupdf.PDF_ENCRYPT_AES_256,
                    owner_pw="synthetic",
                    user_pw="synthetic",
                )
            return document.tobytes()

    return make


@pytest.fixture
def make_docx():
    def make(extras=None, pages=1, document=None):
        parts = {
            "[Content_Types].xml": (
                b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                b'<Default Extension="rels" '
                b'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                b'<Default Extension="xml" ContentType="application/xml"/>'
                b'<Default Extension="txt" ContentType="text/plain"/>'
                b'<Override PartName="/word/document.xml" '
                b'ContentType="application/vnd.openxmlformats-officedocument.'
                b'wordprocessingml.document.main+xml"/></Types>'
            ),
            "_rels/.rels": (
                b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                b'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/'
                b'2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'
            ),
            "word/document.xml": document
            or (
                b'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                b"<w:body><w:p><w:r><w:t>Synthetic Resume</w:t></w:r></w:p></w:body></w:document>"
            ),
            "docProps/app.xml": f'<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Pages>{pages}</Pages></Properties>'.encode(),
            **(extras or {}),
        }
        target = BytesIO()
        with ZipFile(target, "w", ZIP_DEFLATED) as archive:
            for name, value in parts.items():
                archive.writestr(name, value)
        return target.getvalue()

    return make


@pytest.fixture
def layout_document(section_document):
    def make(texts=("Skills", "Python", "Experience"), columns=1, source_format="pdf"):
        doc = section_document([(t, False) for t in texts])
        data = doc.model_dump(mode="json")
        data.update(source_format=source_format, layout_status="supported", warnings=[])
        page = data["layout"]["pages"][0]
        page.update(
            width_pt=600.0,
            height_pt=800.0,
            page_size="Custom",
            margins_pt=dict(top=40.0, bottom=40.0, left=40.0, right=40.0),
            columns=[
                dict(
                    column_id=f"col_{i}",
                    bbox=dict(
                        x0=float(i * 300),
                        y0=0.0,
                        x1=float((i + 1) * 300 if columns == 2 else 600),
                        y1=800.0,
                    ),
                )
                for i in range(columns)
            ],
        )
        for i, b in enumerate(data["sections"][0]["blocks"]):
            x = 340.0 if columns == 2 and i > 0 else 40.0
            b["source_reference"] = (
                dict(page=1, bbox=dict(x0=x, y0=50.0 + i * 30, x1=x + 100, y1=65.0 + i * 30))
                if source_format == "pdf"
                else dict(part="word/document.xml", node_path=[i])
            )
        from app.cdm.codec import load_document

        return load_document(data)

    return make


@pytest.fixture
def reconstruction_browser():
    import os
    from pathlib import Path

    configured = os.environ.get("TEST_RECONSTRUCTION_CHROMIUM")
    if configured:
        if not Path(configured).is_file():
            pytest.fail("TEST_RECONSTRUCTION_CHROMIUM must identify an installed browser")
        return configured
    if os.name == "nt":
        for candidate in (
            "C:/Program Files/Google/Chrome/Application/chrome.exe",
            "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
        ):
            if Path(candidate).is_file():
                return candidate
        pytest.fail("Install Chromium or configure TEST_RECONSTRUCTION_CHROMIUM")
    return None  # Unconfigured Linux uses managed Chromium; CI explicitly selects installed Chrome.


@pytest.fixture
def protected_document(section_document):
    from app.cdm.models import ListBlock, ListItem, Paragraph, Section

    doc = section_document([], "experience")

    def paragraph(identity, text):
        return Paragraph(block_id=identity, type="paragraph", text=text, style_ref="body")

    experience = Section(
        section_id="experience",
        section_type="experience",
        original_heading="Experience",
        blocks=(
            paragraph("job_title", "Software Engineer"),
            paragraph("company", "Example Company"),
            paragraph("dates", "2020–2024"),
            ListBlock(
                block_id="bullets",
                type="list",
                items=(
                    ListItem(
                        item_id="bullet_one",
                        blocks=(paragraph("statement_one", "Exact achievement Café  two spaces"),),
                    ),
                    ListItem(
                        item_id="bullet_two",
                        blocks=(paragraph("statement_two", "Original second statement"),),
                    ),
                ),
            ),
        ),
    )
    return doc.model_copy(
        update={
            "sections": (
                Section(
                    section_id="summary",
                    section_type="professional_summary",
                    original_heading="Summary",
                    blocks=(paragraph("summary_text", "Original summary"),),
                ),
                Section(
                    section_id="skills",
                    section_type="technical_skills",
                    original_heading="Skills",
                    blocks=(paragraph("skill_text", "Python, SQL"),),
                ),
                experience,
                Section(
                    section_id="education",
                    section_type="education",
                    original_heading="Education",
                    blocks=(paragraph("degree", "BSc Computer Science"),),
                ),
            )
        }
    )
