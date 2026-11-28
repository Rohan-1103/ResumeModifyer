import pymupdf as fitz
import pytest

from experiments.document_feasibility.export_docx import export_docx
from experiments.document_feasibility.export_pdf import export_pdf, validate_pdf
from experiments.document_feasibility.extract_docx import extract_docx
from experiments.document_feasibility.guards import protected
from experiments.document_feasibility.measure import compare, geometry_from_render
from experiments.document_feasibility.render_docx import render_docx
from experiments.document_feasibility.run import sample_edits

pytestmark = pytest.mark.fidelity


def test_comparison_detects_moved_missing_and_font_changes(tmp_path):
    reference, identical, moved = (
        tmp_path / f"{name}.pdf" for name in ("reference", "identical", "moved")
    )
    for path, x, size, second in [
        (reference, 36, 11, True),
        (identical, 36, 11, True),
        (moved, 56, 13, False),
    ]:
        with fitz.open() as pdf:
            page = pdf.new_page(width=595, height=842)
            page.insert_text((x, 60), "Experience", fontsize=size)
            if second:
                page.insert_text((36, 90), "Protected content", fontsize=11)
            pdf.save(path)
    good = compare(reference, identical, tmp_path / "good", 3)
    bad = compare(reference, moved, tmp_path / "bad", 3)
    assert good["passed"] and good["pages"][0]["mean_absolute_channel_difference"] == 0
    assert not bad["passed"] and bad["max_landmark_displacement_pt"] >= 20
    assert "Protected content" in bad["missing_span_matches"]
    assert bad["max_font_size_delta_pt"] == 2


@pytest.mark.integration
def test_real_word_table_roundtrip(corpus, tmp_path):
    root, _ = corpus
    source = root / "table_01.docx"
    original = extract_docx(source).require()
    reference = tmp_path / "source.pdf"
    metadata = render_docx(source, reference)
    assert metadata["renderer"] == "Microsoft Word" and metadata["pages"] == 1
    measured = geometry_from_render(original, reference)
    assert measured.text == original.text and measured.blocks[0].x > 0
    assert next(b.y for b in measured.blocks if b.text == "Software Engineer") > next(
        b.y for b in measured.blocks if b.section == "summary" and not b.heading
    )
    baseline_docx = tmp_path / "baseline.docx"
    export_docx(measured, baseline_docx)
    baseline_pdf = tmp_path / "baseline.pdf"
    render_docx(baseline_docx, baseline_pdf)
    metrics = compare(reference, baseline_pdf, tmp_path / "comparison", 4)
    assert metrics["passed"]
    working = sample_edits(measured)
    assert protected(working) == protected(measured)
    export_docx(working, tmp_path / "modified.docx")
    render_docx(tmp_path / "modified.docx", tmp_path / "modified.pdf")
    assert validate_pdf(working, tmp_path / "modified.pdf")["text_valid"]


@pytest.mark.integration
def test_two_column_and_multipage_exports(corpus, tmp_path):
    from experiments.document_feasibility.extract_pdf import extract_pdf

    root, _ = corpus
    for name in ("two_column_01", "multi_pdf_01"):
        original = extract_pdf(root / f"{name}.pdf").require()
        working = sample_edits(original)
        evidence = export_pdf(working, tmp_path / f"{name}.pdf")
        assert evidence["page_count"] == len(original.pages)
        assert evidence["text_valid"]
