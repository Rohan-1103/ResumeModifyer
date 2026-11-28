from dataclasses import replace

import pymupdf as fitz
import pytest
from docx import Document

from experiments.document_feasibility.export_docx import export_docx
from experiments.document_feasibility.export_pdf import export_pdf, validate_pdf
from experiments.document_feasibility.extract_docx import extract_docx
from experiments.document_feasibility.guards import apply_edit
from experiments.document_feasibility.models import DocumentError

from .test_unit import edit_for


@pytest.mark.integration
def test_U00_T08_real_chromium(basic, tmp_path):
    document = apply_edit(basic, edit_for(basic))
    document = apply_edit(document, edit_for(document, "summary"))
    path = tmp_path / "export.pdf"
    evidence = export_pdf(document, path)
    assert evidence["text_valid"] and evidence["clipping_findings"] == []
    with fitz.open(path) as pdf:
        assert "Docker" in pdf[0].get_text()
        assert "Software Engineer | Example Labs | 2022-2025" in pdf[0].get_text()


@pytest.mark.integration
@pytest.mark.parametrize("source", ["pdf", "docx"])
def test_U00_T09_editable_docx(basic, corpus, tmp_path, source):
    root, _ = corpus
    document = basic if source == "pdf" else extract_docx(root / "table_01.docx").require()
    document = apply_edit(document, edit_for(document))
    evidence = export_docx(document, tmp_path / "export.docx")
    doc = Document(evidence["path"])
    assert "Python, SQL, Docker" in [p.text for p in doc.paragraphs]
    if source == "docx":
        assert len(doc.tables) == 1
        assert doc.tables[0].cell(1, 1).text == "\nMaintained release tools."


@pytest.mark.security
def test_overflow_blocks_export(basic, tmp_path):
    document = apply_edit(basic, edit_for(basic, "summary", text="Long summary " * 1000))
    path = tmp_path / "overflow.pdf"
    with pytest.raises(DocumentError, match="EXPORT_OVERFLOW"):
        export_pdf(document, path)
    assert not path.exists()


@pytest.mark.security
def test_reopened_export_mismatch(basic, corpus):
    root, _ = corpus
    changed = apply_edit(basic, edit_for(basic))
    with pytest.raises(DocumentError, match="EXPORT_TEXT_MISMATCH"):
        validate_pdf(changed, root / "single_01.pdf")


@pytest.mark.security
@pytest.mark.parametrize("exporter", [export_pdf, export_docx])
def test_protected_export_tampering(basic, tmp_path, exporter):
    block = basic.blocks[-1]
    changed = replace(basic, blocks=basic.blocks[:-1] + (replace(block, text="Invented degree"),))
    with pytest.raises(DocumentError, match="PROTECTED_CONTENT_CHANGED"):
        exporter(changed, tmp_path / "forged")


@pytest.mark.security
@pytest.mark.parametrize("exporter", [export_pdf, export_docx])
def test_source_overwrite_blocked(basic, exporter):
    from pathlib import Path

    with pytest.raises(DocumentError, match="IMMUTABLE_SOURCE"):
        exporter(basic, Path(basic.source))


@pytest.mark.security
def test_source_hash_changed(basic, tmp_path):
    path = tmp_path / "changed.pdf"
    path.write_bytes(b"%PDF-changed")
    with pytest.raises(DocumentError, match="SOURCE_HASH_MISMATCH"):
        export_docx(replace(basic, source=str(path)), tmp_path / "result.docx")


@pytest.mark.security
def test_structure_and_heading_tampering(basic, tmp_path):
    with pytest.raises(DocumentError, match="STRUCTURE_CHANGED"):
        export_pdf(replace(basic, blocks=basic.blocks[:-1]), tmp_path / "forged.pdf")
    blocks = tuple(replace(b, text="Overwritten") if b.heading else b for b in basic.blocks)
    with pytest.raises(DocumentError, match="PROTECTED_HEADING"):
        export_pdf(replace(basic, blocks=blocks), tmp_path / "forged.pdf")
