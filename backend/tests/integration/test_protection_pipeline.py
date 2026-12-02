from pathlib import Path
from uuid import UUID

import pytest

from app.cdm.baseline import OriginalDocument, protected_digest
from app.cdm.codec import dump_document
from app.parsing.pdf import extract_pdf
from app.protection.contracts import ContentIntent
from app.protection.service import ProtectionError, validate_completed_document, validate_operations
from app.reconstruction.fidelity import compare_pdf
from app.reconstruction.renderer import render_layout
from app.reconstruction.service import build_layout
from tests.protection_helpers import batch

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_parser_protection_and_actual_render_preserve_original(reconstruction_browser):
    path = (
        Path(__file__).resolve().parents[3]
        / "experiments/document_feasibility/fixtures/single_01.pdf"
    )
    source = path.read_bytes()
    parsed = extract_pdf(source, UUID(int=11))
    assert parsed.document
    original = OriginalDocument(document=parsed.document)
    before = original.canonical_json
    styles = {
        key: style.model_copy(update={"space_after_pt": 2.0})
        for key, style in original.document.styles.items()
    }
    candidate = original.working_copy().model_copy(update={"styles": styles})
    receipt = validate_completed_document(
        original, original.document, candidate, mode="B", expected_revision=1
    )
    assert receipt.protection_passed and not receipt.grants_edit_permission
    with pytest.raises(ProtectionError, match="PROTECTED_OPERATION"):
        validate_operations(
            original,
            original.document,
            batch(
                original.document,
                ContentIntent(
                    operation="delete", target_id=original.document.sections[0].blocks[0].block_id
                ),
            ),
            mode="B",
        )
    layout = build_layout(candidate)
    rendered = await render_layout(candidate, layout, executable_path=reconstruction_browser)
    assert compare_pdf(candidate, layout, rendered, source).passed
    assert original.canonical_json == before
    assert protected_digest(candidate) == original.protected_hash
    assert dump_document(original.document) == before
