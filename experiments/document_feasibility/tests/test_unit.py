import json
from dataclasses import FrozenInstanceError, replace

import pytest

from experiments.document_feasibility.extract_docx import extract_docx
from experiments.document_feasibility.extract_pdf import extract_pdf
from experiments.document_feasibility.guards import Edit, apply_edit, protected, validate_protected
from experiments.document_feasibility.models import CDM, DocumentError, Extraction
from experiments.document_feasibility.reconstruct import to_html

pytestmark = pytest.mark.unit


def edit_for(document, section="skills", **overrides):
    target = next(b for b in document.blocks if b.section == section and not b.heading)
    args = {
        "target": target.id,
        "operation": "add_skill" if section == "skills" else "replace_summary",
        "text": "Docker"
        if section == "skills"
        else "Software engineer focused on reliable services.",
        "revision": document.revision,
        "baseline_hash": document.digest,
        "approved": True,
        "confirmed": True,
    }
    return Edit(**(args | overrides))


@pytest.mark.parametrize("name", [f"single_{i:02}.pdf" for i in range(1, 5)])
def test_U00_T01_single_column(corpus, name):
    root, manifest = corpus
    expected = next(e for e in manifest if e["path"] == name)["expected"]
    result = extract_pdf(root / name).require()
    assert list(result.text) == expected["expected_text"]
    assert (result.pages[0].width, result.pages[0].height) == (595, 842)


@pytest.mark.parametrize("name", [f"two_column_{i:02}.pdf" for i in range(1, 4)])
def test_U00_T02_two_column(corpus, name):
    root, manifest = corpus
    expected = next(e for e in manifest if e["path"] == name)["expected"]
    result = extract_pdf(root / name).require()
    assert list(result.text) == expected["expected_text"]
    assert result.pages[0].columns == 2


@pytest.mark.parametrize("name", ["table_01.docx", "table_02.docx"])
def test_U00_T03_table_docx(corpus, name):
    root, manifest = corpus
    expected = next(e for e in manifest if e["path"] == name)["expected"]
    result = extract_docx(root / name).require()
    assert list(result.text) == expected["expected_text"]
    assert len([b for b in result.blocks if b.anchor.startswith("t:")]) == 4


def test_U00_T04_layout_metadata(basic, tmp_path):
    html = to_html(basic)
    assert "width:595.0pt" in html and "height:842.0pt" in html
    assert all(f"left:{b.x:.4f}pt" in html and f"top:{b.y:.4f}pt" in html for b in basic.blocks)
    assert all(f"font-size:{b.size:.4f}pt" in html for b in basic.blocks)
    assert basic.pages[0].margins == (36, 36, 36, 36)
    basic.save(tmp_path / "original.json")
    assert json.loads((tmp_path / "original.json").read_text())["source_hash"] == basic.source_hash
    assert CDM.load(tmp_path / "original.json") == basic


def test_U00_T05_confirmed_skill(basic):
    updated = apply_edit(basic, edit_for(basic))
    assert "Python, SQL, Docker" in updated.text
    assert [(a.id, a.text, b.text) for a, b in zip(basic.blocks, updated.blocks) if a != b] == [
        ("b0005", "Python, SQL", "Python, SQL, Docker")
    ]
    assert "Python, SQL, Docker" not in basic.text


def test_U00_T06_summary_only(basic):
    updated = apply_edit(basic, edit_for(basic, "summary"))
    assert all(a == b for a, b in zip(basic.blocks, updated.blocks) if a.section != "summary")
    assert basic.revision == 1 and updated.revision == 2
    with pytest.raises(FrozenInstanceError):
        basic.revision = 9


def test_U00_T07_experience_exact(basic):
    updated = apply_edit(basic, edit_for(basic))
    updated = apply_edit(updated, edit_for(updated, "summary"))
    validate_protected(basic, updated)
    assert protected(basic) == protected(updated)
    assert [b.text for b in basic.blocks if b.section == "experience"] == [
        b.text for b in updated.blocks if b.section == "experience"
    ]


@pytest.mark.parametrize(
    "name,reason",
    [
        ("scan_01.pdf", "OCR_REQUIRED"),
        ("scan_02.pdf", "OCR_REQUIRED"),
        ("graphic_01.pdf", "UNSUPPORTED_GRAPHICS"),
        ("graphic_02.pdf", "AMBIGUOUS_READING_ORDER"),
        ("table_03.docx", "UNSUPPORTED_TABLE"),
    ],
)
def test_U00_T10_unsupported(corpus, name, reason):
    root, _ = corpus
    result = (extract_docx if name.endswith("docx") else extract_pdf)(root / name)
    assert result.status == "unsupported" and reason in result.reasons
    with pytest.raises(DocumentError):
        result.require()


def test_empty_result_and_html(basic):
    with pytest.raises(DocumentError):
        Extraction("supported", ()).require()
    with pytest.raises(DocumentError):
        to_html(replace(basic, blocks=()))


@pytest.mark.parametrize(
    "name", ["multi_pdf_01.pdf", "multi_pdf_02.pdf", "multi_docx_01.docx", "multi_docx_02.docx"]
)
def test_multi_page(corpus, name):
    root, manifest = corpus
    document = (extract_docx if name.endswith("docx") else extract_pdf)(root / name).require()
    expected = next(e for e in manifest if e["path"] == name)["expected"]
    assert list(document.text) == expected["expected_text"]
    assert len(document.pages) == expected["pages"]


def test_corpus_manifest(corpus):
    root, entries = corpus
    assert len(entries) == 20
    assert len({e["id"] for e in entries}) == 20
    assert len({e["family"] for e in entries}) == 8
    assert all((root / e["path"]).is_file() for e in entries)


def test_transport_normalization_preserves_internal_spaces():
    from experiments.document_feasibility.export_pdf import normalized

    assert normalized(["First line \n \nSecond line\r\n"]) == "First line Second line"
    assert normalized(["Meaningful  spacing"]) != normalized(["Meaningful spacing"])
