"""Actual Chromium and independent synthetic U00 corpus, not mocked rendering."""

import json
from pathlib import Path
from uuid import UUID

import pymupdf
import pytest

from app.cdm.codec import dump_document
from app.parsing.docx import extract_docx
from app.parsing.pdf import extract_pdf
from app.reconstruction.fidelity import compare_pdf, normalized
from app.reconstruction.html import logical_text
from app.reconstruction.renderer import render_layout
from app.reconstruction.service import ReconstructionError, build_layout

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]
FIXTURES = Path(__file__).resolve().parents[3] / "experiments/document_feasibility/fixtures"
MANIFEST = json.loads((FIXTURES / "manifest.json").read_text())
CASES = [f for f in MANIFEST if f["family"] in {"single", "two_column", "multi_pdf", "sidebar"}]


@pytest.mark.parametrize("fixture", CASES, ids=[f["id"] for f in CASES])
async def test_U10_native_pdf_fidelity(fixture, reconstruction_browser, tmp_path):
    source = (FIXTURES / fixture["path"]).read_bytes()
    parsed = extract_pdf(source, UUID(int=10))
    assert parsed.document is not None
    doc = parsed.document
    before = dump_document(doc)
    plan = build_layout(doc)
    assert plan.status != "blocked", plan.reasons
    rendered = await render_layout(doc, plan, executable_path=reconstruction_browser)
    report = compare_pdf(doc, plan, rendered, source)
    (tmp_path / "fidelity.json").write_text(report.model_dump_json(indent=2))
    (tmp_path / "rendered.pdf").write_bytes(rendered.pdf)
    with pymupdf.open(stream=source, filetype="pdf") as pdf:
        for i, page in enumerate(pdf):
            page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(tmp_path / f"source-{i + 1}.png")
    with pymupdf.open(stream=rendered.pdf, filetype="pdf") as pdf:
        for i, page in enumerate(pdf):
            page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(tmp_path / f"output-{i + 1}.png")
    assert report.passed, report.model_dump()
    assert normalized(tuple(t for s in doc.sections for t in logical_text(s.blocks))) == normalized(
        tuple(fixture["expected"]["expected_text"])
    )
    assert dump_document(doc) == before


async def test_U10_T07_actual_overflow_is_blocked(layout_document, reconstruction_browser):
    doc = layout_document(texts=("LongWord" * 300,))
    with pytest.raises(ReconstructionError, match="RECONSTRUCTION_OVERFLOW"):
        await render_layout(doc, build_layout(doc), executable_path=reconstruction_browser)


async def test_actual_overlap_is_blocked(layout_document, reconstruction_browser):
    doc = layout_document(texts=("First original", "Second original"))
    first, second = doc.sections[0].blocks
    second = second.model_copy(update={"source_reference": first.source_reference})
    doc = doc.model_copy(
        update={"sections": (doc.sections[0].model_copy(update={"blocks": (first, second)}),)}
    )
    with pytest.raises(ReconstructionError, match="RECONSTRUCTION_OVERFLOW"):
        await render_layout(doc, build_layout(doc), executable_path=reconstruction_browser)


async def test_native_docx_structure_remains_review_only(native_docx, reconstruction_browser):
    def build(doc):
        doc.add_paragraph("Synthetic original")
        table = doc.add_table(rows=2, cols=2)
        for i, cell in enumerate(c for r in table.rows for c in r.cells):
            cell.text = f"Cell {i}"

    source = native_docx(build)
    parsed = extract_docx(source, UUID(int=11))
    assert parsed.document
    plan = build_layout(parsed.document)
    assert plan.status == "needs_review", plan.reasons
    assert "TABLE_APPEARANCE_UNVERIFIED" in plan.reasons
    assert "PAGINATION_UNVERIFIED" in plan.reasons
    result = await render_layout(parsed.document, plan, executable_path=reconstruction_browser)
    with pymupdf.open(stream=result.pdf, filetype="pdf") as pdf:
        assert (
            normalized(tuple(p.get_text() for p in pdf))
            == "Synthetic original Cell 0 Cell 1 Cell 2 Cell 3"
        )
    assert not result.grants_edit_permission


@pytest.mark.parametrize("name", ["graphic_01.pdf", "graphic_02.pdf"])
async def test_complex_original_is_blocked(name):
    parsed = extract_pdf((FIXTURES / name).read_bytes(), UUID(int=12))
    assert parsed.document
    plan = build_layout(parsed.document)
    assert plan.status == "blocked" and not plan.pages
