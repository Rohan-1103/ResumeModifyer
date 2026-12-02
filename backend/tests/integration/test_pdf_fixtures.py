"""Production parser fidelity against independent, synthetic U00 expected text."""

import json
from pathlib import Path
from uuid import UUID

import pytest

from app.cdm.models import Paragraph, Table
from app.parsing.pdf import extract_pdf

pytestmark = pytest.mark.integration
FIXTURES = Path(__file__).resolve().parents[3] / "experiments/document_feasibility/fixtures"
CASES = [
    f for f in json.loads((FIXTURES / "manifest.json").read_text()) if f["source_format"] == "pdf"
]


def content_text(blocks):
    for block in blocks:
        if isinstance(block, Paragraph):
            yield block.text
        elif isinstance(block, Table):
            for row in block.rows:
                for cell in row.cells:
                    yield from content_text(cell.blocks)


@pytest.mark.parametrize("fixture", CASES, ids=[f["id"] for f in CASES])
def test_production_parser_fixture_content(fixture):
    source = (FIXTURES / fixture["path"]).read_bytes()
    result = extract_pdf(source, UUID(int=6))
    if fixture["family"] == "scan":
        assert result.status == "ocr_required" and result.document is None
        return
    assert result.document, result.reasons
    actual = [text for section in result.document.sections for text in content_text(section.blocks)]
    expected = list(fixture["expected"]["expected_text"])
    if fixture["id"] == "graphic_02":
        # generate_fixtures.py explicitly adds this visible label outside its manifest lines.
        expected.append("Rotated")
    # Graphic/sidebar layouts require review, but their visible decoded text must survive.
    assert sorted(actual) == sorted(expected)
    if fixture["family"] in {"single", "two_column", "multi_pdf"}:
        assert actual == expected
    assert source == (FIXTURES / fixture["path"]).read_bytes()
