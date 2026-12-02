import hashlib
import json

import pytest
from pydantic import ValidationError

from app.cdm.baseline import OriginalDocument, canonical_protected_content, protected_digest
from app.cdm.codec import document_data, dump_document, load_document
from app.protection.contracts import ContentIntent, FormatIntent, StyleDelta
from app.protection.service import ProtectionError, validate_operations
from tests.protection_helpers import batch, candidate_text, check

pytestmark = pytest.mark.unit


def test_U11_T01_unchanged_exact_representation(protected_document):
    doc = protected_document
    before = dump_document(doc)
    result = check(doc, load_document(before))
    assert result.protection_passed and not result.grants_edit_permission
    canonical = canonical_protected_content(doc)
    assert protected_digest(doc) == hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert [s["id"] for s in json.loads(canonical)["sections"]] == ["experience", "education"]
    assert dump_document(doc) == before


@pytest.mark.parametrize(
    "identity,value",
    [
        ("job_title", "Senior Engineer"),
        ("company", "Invented Employer"),
        ("dates", "2019–2025"),
        ("degree", "Invented PhD"),
    ],
)
def test_U11_T02_T03_T04_T09_content_changes_denied(protected_document, identity, value):
    doc = protected_document
    with pytest.raises(ProtectionError, match="PROTECTED_CONTENT_CHANGED"):
        check(doc, candidate_text(doc, identity, value))
    intent = ContentIntent(operation="replace_content", target_id=identity)
    with pytest.raises(ProtectionError, match="PROTECTED_OPERATION"):
        validate_operations(OriginalDocument(document=doc), doc, batch(doc, intent), mode="B")


@pytest.mark.parametrize("change", ["remove", "add", "reorder"])
def test_U11_T05_T06_T10_bullet_structure_is_protected(protected_document, change):
    data = document_data(protected_document)
    items = data["sections"][2]["blocks"][3]["items"]
    if change == "remove":
        items.pop()
    elif change == "add":
        items.append(
            {
                "item_id": "invented_item",
                "blocks": [
                    {"block_id": "invented", "type": "paragraph", "text": "Increased sales 90%"}
                ],
            }
        )
    else:
        items.reverse()
    with pytest.raises(ProtectionError, match="PROTECTED_CONTENT_CHANGED"):
        check(protected_document, load_document(data))


@pytest.mark.parametrize(
    "values",
    [
        {"font_size_pt": 14.0},
        {"space_before_pt": 4.0, "space_after_pt": 8.0},
        {"font_size_pt": 18.0, "line_height_pt": 20.0},
    ],
)
def test_U11_T07_T08_bounded_formatting_passes(protected_document, values):
    doc = protected_document
    styled = doc.model_copy(
        update={"styles": {**doc.styles, "body": doc.styles["body"].model_copy(update=values)}}
    )
    assert check(doc, styled).protection_passed
    assert protected_digest(styled) == protected_digest(doc)
    intent = FormatIntent(operation="format", target_id="job_title", changes=StyleDelta(**values))
    assert validate_operations(
        OriginalDocument(document=doc), doc, batch(doc, intent), mode="A"
    ).protection_passed


@pytest.mark.parametrize("change", ["flag", "type", "format_flag", "lock"])
def test_U11_T11_frontend_flags_cannot_unlock(protected_document, change):
    data = document_data(protected_document)
    if change == "flag":
        data["sections"][2]["content_protected"] = False
    elif change == "type":
        data["sections"][2].update(section_type="technical_skills", content_protected=False)
    elif change == "format_flag":
        data["sections"][2]["formatting_editable"] = False
    else:
        data["protection"]["additional_locked_section_ids"] = ["summary"]
    with pytest.raises((ProtectionError, ValueError)):
        check(protected_document, load_document(data))
    with pytest.raises(ValidationError):
        FormatIntent.model_validate(
            {
                "operation": "format",
                "target_id": "job_title",
                "changes": {"font_size_pt": 14},
                "editable": True,
            }
        )


@pytest.mark.parametrize(
    "value",
    [
        "Exact achievement Cafe\u0301  two spaces",
        "Exact achievement Café two spaces",
        "Exact achievement Café\u00a0 two spaces",
        "Exact achievement Café  two spaces\n",
        "Exact achievement Cafе  two spaces",  # Cyrillic е is not Latin e.
    ],
)
def test_U11_T12_no_unicode_or_whitespace_normalization(protected_document, value):
    with pytest.raises(ProtectionError, match="PROTECTED_CONTENT_CHANGED"):
        check(protected_document, candidate_text(protected_document, "statement_one", value))


def test_mode_and_additional_locks(protected_document):
    doc = protected_document
    summary = candidate_text(doc, "summary_text", "Proposed summary")
    with pytest.raises(ProtectionError, match="PROTECTED_CONTENT_CHANGED"):
        check(doc, summary, mode="A")
    assert check(doc, summary, mode="B").protection_passed
    assert not check(doc, summary, mode="B").grants_edit_permission
    data = document_data(doc)
    data["protection"]["additional_locked_section_ids"] = ["skills"]
    locked = load_document(data)
    with pytest.raises(ProtectionError, match="PROTECTED_CONTENT_CHANGED"):
        check(locked, candidate_text(locked, "skill_text", "Invented skill"))


def test_out_of_bounds_or_hidden_content_formatting_denied(protected_document):
    doc = protected_document
    for values in (
        {"font_size_pt": 2.0},
        {"font_size_pt": 72.0},
        {"space_after_pt": 500.0},
        {"color": "#FFFFFF"},
        {"font_family": "Other font"},
        {"line_height_pt": 8.0},
    ):
        changed = doc.model_copy(
            update={"styles": {**doc.styles, "body": doc.styles["body"].model_copy(update=values)}}
        )
        with pytest.raises(ProtectionError, match="FORMATTING_NOT_ALLOWED"):
            check(doc, changed)


def test_format_run_split_preserves_exact_logical_text(protected_document):
    doc = protected_document
    data = document_data(doc)
    p = data["sections"][2]["blocks"][0]
    p["runs"] = [
        {"run_id": "run_a", "text": "Software "},
        {"run_id": "run_b", "text": "Engineer", "style_ref": "heading"},
    ]
    # The style reference may only change the allowlisted formatting dimensions.
    data["styles"]["heading"] = {**data["styles"]["body"], "font_size_pt": 16.0}
    original = load_document({**document_data(doc), "styles": data["styles"]})
    assert check(original, load_document(data)).protection_passed
