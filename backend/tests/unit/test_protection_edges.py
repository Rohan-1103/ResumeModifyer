from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.cdm.baseline import OriginalDocument
from app.cdm.codec import document_data, load_document
from app.cdm.models import SourceReference, TextRun
from app.protection.contracts import ContentIntent, FormatIntent, StyleDelta
from app.protection.service import (
    Guard,
    ProtectionError,
    targets,
    validate_completed_document,
    validate_operations,
)
from tests.protection_helpers import batch, candidate_text, check

pytestmark = pytest.mark.unit


def test_permitted_run_merge_and_style_binding(protected_document):
    data = document_data(protected_document)
    data["styles"]["alternate"] = {**data["styles"]["body"], "font_size_pt": 14.0}
    p = data["sections"][2]["blocks"][0]
    p["runs"] = [
        {"run_id": "split_a", "text": "Software "},
        {"run_id": "split_b", "text": "Engineer"},
    ]
    doc = load_document(data)
    p["runs"] = []
    p["style_ref"] = "alternate"
    assert check(doc, load_document(data)).protection_passed


def test_moving_from_format_locked_section_cannot_change_style(protected_document):
    data = document_data(protected_document)
    data["styles"]["alternate"] = {**data["styles"]["body"], "font_size_pt": 14.0}
    data["sections"][1]["formatting_editable"] = False
    doc = load_document(data)
    node = data["sections"][1]["blocks"].pop()
    node["style_ref"] = "alternate"
    data["sections"][0]["blocks"].append(node)
    with pytest.raises(ProtectionError, match="FORMATTING_LOCKED"):
        check(doc, load_document(data))


def test_new_run_in_format_locked_section_is_denied(protected_document):
    data = document_data(protected_document)
    data["sections"][2]["formatting_editable"] = False
    doc = load_document(data)
    p = data["sections"][2]["blocks"][0]
    p["runs"] = [{"run_id": "new_run", "text": p["text"]}]
    with pytest.raises(ProtectionError, match="FORMATTING_LOCKED"):
        check(doc, load_document(data))


def test_inserted_content_in_format_locked_editable_section_is_denied(protected_document):
    data = document_data(protected_document)
    data["sections"][1]["formatting_editable"] = False
    doc = load_document(data)
    data["sections"][1]["blocks"].append(
        {"block_id": "new_content", "type": "paragraph", "text": "Candidate text"}
    )
    with pytest.raises(ProtectionError, match="FORMATTING_LOCKED"):
        check(doc, load_document(data))


def test_new_run_cannot_claim_unattached_evidence(protected_document):
    data = document_data(protected_document)
    data["evidence"] = [{"evidence_id": "proof", "kind": "source", "source_reference": {"page": 1}}]
    doc = load_document(data)
    p = data["sections"][2]["blocks"][0]
    p["runs"] = [{"run_id": "new_run", "text": p["text"], "evidence_ids": ["proof"]}]
    with pytest.raises(ProtectionError, match="PROVENANCE_CHANGED"):
        check(doc, load_document(data))


def test_mode_a_preserves_current_summary_after_earlier_mode_b_change(protected_document):
    original = OriginalDocument(document=protected_document)
    current = candidate_text(
        protected_document, "summary_text", "Previously accepted summary"
    ).model_copy(update={"revision": 2})
    candidate = candidate_text(current, "skill_text", "Python, SQL, Git")
    assert validate_completed_document(
        original, current, candidate, mode="A", expected_revision=2
    ).protection_passed
    with pytest.raises(ProtectionError, match="PROTECTED_CONTENT_CHANGED"):
        validate_completed_document(
            original,
            current,
            candidate_text(current, "summary_text", "Original summary"),
            mode="A",
            expected_revision=2,
        )


def test_invalid_document_is_sanitized(protected_document):
    bad = type(protected_document).model_construct(
        **{
            **protected_document.model_dump(mode="python"),
            "default_style_ref": "private_invalid_style",
        }
    )
    with pytest.raises(ProtectionError, match="^INVALID_PROTECTION_DOCUMENT$"):
        check(protected_document, bad)


def test_image_dimensions_are_not_an_unbounded_formatting_escape():
    doc = load_document((Path(__file__).parents[1] / "fixtures/cdm/pdf.json").read_bytes())
    data = document_data(doc)
    data["sections"][4]["blocks"][0]["width_pt"] = 100.0
    with pytest.raises(ProtectionError, match="FORMATTING_NOT_ALLOWED"):
        check(doc, load_document(data))


@pytest.mark.parametrize(
    "kind",
    [
        "Section",
        "Paragraph",
        "TextRun",
        "Table",
        "TableRow",
        "TableCell",
        "ListBlock",
        "ListItem",
        "ImageBlock",
    ],
)
def test_all_protected_descendants_deny_operations(kind):
    doc = load_document((Path(__file__).parents[1] / "fixtures/cdm/pdf.json").read_bytes())
    key = next(
        key
        for key, t in targets(doc).items()
        if type(t.node).__name__ == kind and t.owner.content_protected
    )
    with pytest.raises(ProtectionError, match="PROTECTED_OPERATION"):
        validate_operations(
            OriginalDocument(document=doc),
            doc,
            batch(doc, ContentIntent(operation="delete", target_id=key)),
            mode="B",
        )


@pytest.mark.parametrize(
    "intent",
    [
        ContentIntent(operation="move", target_id="skill_text", destination_id="job_title"),
        ContentIntent(operation="reorder", target_id="skills", affected_ids=("statement_one",)),
        ContentIntent(operation="replace_content", target_id="missing_node"),
    ],
)
def test_destinations_and_affected_nodes_are_checked(protected_document, intent):
    with pytest.raises(ProtectionError):
        validate_operations(
            OriginalDocument(document=protected_document),
            protected_document,
            batch(protected_document, intent),
            mode="B",
        )


def test_valid_content_intent_still_grants_no_authority(protected_document):
    doc = protected_document
    intent = ContentIntent(operation="replace_content", target_id="summary_text")
    with pytest.raises(ProtectionError):
        validate_operations(OriginalDocument(document=doc), doc, batch(doc, intent), mode="A")
    assert not validate_operations(
        OriginalDocument(document=doc), doc, batch(doc, intent), mode="B"
    ).grants_edit_permission
    # A harmless claimed intent cannot authorize a malicious completed document.
    with pytest.raises(ProtectionError):
        check(doc, candidate_text(doc, "job_title", "Invented title"))


@pytest.mark.parametrize(
    "values",
    [
        {},
        {"font_size_pt": None},
        {"color": "#FFFFFF"},
        {"font_size_pt": 7.9},
        {"space_before_pt": -1.0},
    ],
)
def test_invalid_format_deltas(values):
    with pytest.raises(ValidationError):
        StyleDelta.model_validate(values)


@pytest.mark.parametrize(
    "change",
    [
        "unknown",
        "move_no_destination",
        "extra_destination",
        "duplicates",
        "editable",
        "mixed_payload",
    ],
)
def test_intent_schema_fail_closed(change, protected_document):
    operation = {"operation": "delete", "target_id": "job_title"}
    if change == "unknown":
        operation["operation"] = "execute_code"
    elif change == "move_no_destination":
        operation["operation"] = "move"
    elif change == "extra_destination":
        operation["destination_id"] = "summary_text"
    elif change == "duplicates":
        operation["affected_ids"] = ["job_title", "job_title"]
    elif change == "editable":
        operation["editable"] = True
    else:
        operation = {
            "operation": "format",
            "target_id": "job_title",
            "changes": {"font_size_pt": 14.0},
            "text": "Fabricated",
        }
    doc = protected_document
    invalid = batch(doc, ContentIntent(operation="delete", target_id="job_title")).model_dump(
        mode="json"
    )
    invalid["operations"] = [operation]
    with pytest.raises(ProtectionError, match="INVALID_OPERATION_INTENT"):
        validate_operations(OriginalDocument(document=doc), doc, invalid, mode="B")


def test_shared_style_and_literal_binding_respect_format_locks(protected_document):
    data = document_data(protected_document)
    data["sections"][2]["formatting_editable"] = False
    data["styles"]["alternate"] = {**data["styles"]["body"]}
    doc = load_document(data)
    styled = doc.model_copy(
        update={
            "styles": {
                **doc.styles,
                "body": doc.styles["body"].model_copy(update={"font_size_pt": 14.0}),
            }
        }
    )
    with pytest.raises(ProtectionError, match="FORMATTING_LOCKED"):
        check(doc, styled)
    for key in ("body", "job_title"):
        with pytest.raises(ProtectionError, match="FORMATTING_LOCKED"):
            validate_operations(
                OriginalDocument(document=doc),
                doc,
                batch(
                    doc,
                    FormatIntent(
                        operation="format", target_id=key, changes=StyleDelta(font_size_pt=14.0)
                    ),
                ),
                mode="B",
            )
    data["sections"][2]["blocks"][0]["style_ref"] = "alternate"
    with pytest.raises(ProtectionError, match="FORMATTING_LOCKED"):
        check(doc, load_document(data))


def test_reassigning_text_to_existing_hidden_run_is_denied(protected_document):
    data = document_data(protected_document)
    data["styles"]["hidden"] = {**data["styles"]["body"], "color": "#FFFFFF"}
    p = data["sections"][2]["blocks"][0]
    p["runs"] = [
        {"run_id": "black_run", "text": p["text"]},
        {"run_id": "white_run", "text": "", "style_ref": "hidden"},
    ]
    doc = load_document(data)
    p["runs"][1]["text"] = p["runs"][0]["text"]
    p["runs"][0]["text"] = ""
    with pytest.raises(ProtectionError, match="FORMATTING_NOT_ALLOWED"):
        check(doc, load_document(data))


@pytest.mark.parametrize(
    "change", ["source", "section_order", "style_keys", "provenance", "geometry"]
)
def test_completed_metadata_is_not_a_formatting_escape(protected_document, change):
    doc = protected_document
    data = document_data(doc)
    if change == "source":
        data["source_sha256"] = "f" * 64
    elif change == "section_order":
        data["sections"][0], data["sections"][1] = data["sections"][1], data["sections"][0]
    elif change == "style_keys":
        data["styles"]["extra"] = {**data["styles"]["body"]}
    elif change == "provenance":
        data["sections"][2]["blocks"][0]["source_reference"] = {"page": 1}
    else:
        data["layout"]["pages"][0]["margins_pt"]["top"] = 30.0
    with pytest.raises(ProtectionError):
        check(doc, load_document(data))


@pytest.mark.parametrize("field,value", [("document_id", uuid4()), ("document_digest", "0" * 64)])
def test_stale_source_intent(protected_document, field, value):
    doc = protected_document
    intent = batch(doc, ContentIntent(operation="replace_content", target_id="skill_text"))
    with pytest.raises(ProtectionError, match="STALE_OPERATION_INTENT"):
        validate_operations(
            OriginalDocument(document=doc), doc, intent.model_copy(update={field: value}), mode="B"
        )


def test_corrupt_current_invalid_baseline_revision_and_mode(protected_document):
    doc = protected_document
    bad = candidate_text(doc, "job_title", "Tampered current")
    with pytest.raises(ProtectionError, match="PROTECTED_CONTENT_CHANGED"):
        Guard.create(OriginalDocument(document=doc), bad, "B", 1)
    for expected in (True, 0, 2):
        with pytest.raises(ProtectionError, match="REVISION_CONFLICT"):
            Guard.create(OriginalDocument(document=doc), doc, "B", expected)
    with pytest.raises(ProtectionError, match="INVALID_MODIFICATION_MODE"):
        Guard.create(OriginalDocument(document=doc), doc, "C", 1)
    fake = OriginalDocument.model_construct(document=doc.model_copy(update={"revision": 2}))
    with pytest.raises(ProtectionError, match="INVALID_ORIGINAL_BASELINE"):
        Guard.create(fake, doc, "B", 1)
    with pytest.raises(ProtectionError, match="REVISION_CONFLICT"):
        check(doc, doc.model_copy(update={"revision": 3}))
    assert check(doc, doc.model_copy(update={"revision": 2})).candidate_digest is not None


def test_semantic_experience_can_only_strengthen_original_locks(protected_document):
    data = document_data(protected_document)
    data["sections"] = data["sections"][:2]
    data["sections"][1]["blocks"] = [
        {"type": "paragraph", "block_id": "misleading_heading", "text": "Experience"},
        {"type": "paragraph", "block_id": "history", "text": "Engineer 2020-2024"},
    ]
    doc = load_document(data)
    with pytest.raises(ProtectionError):
        check(doc, candidate_text(doc, "history", "Invented history"))


def test_section_analysis_failure_is_fail_closed(protected_document, monkeypatch):
    def unavailable(*args):
        raise ValueError("private parser details")

    monkeypatch.setattr("app.protection.service.identify_sections", unavailable)
    with pytest.raises(ProtectionError, match="^PROTECTION_ANALYSIS_UNAVAILABLE$"):
        check(protected_document, protected_document)


def test_new_run_provenance_and_unknown_format_target(protected_document):
    doc = protected_document
    p = doc.sections[2].blocks[0]
    p = p.model_copy(
        update={
            "runs": (
                TextRun(run_id="new_run", text=p.text, source_reference=SourceReference(page=1)),
            )
        }
    )
    section = doc.sections[2].model_copy(update={"blocks": (p, *doc.sections[2].blocks[1:])})
    changed = doc.model_copy(update={"sections": (*doc.sections[:2], section, doc.sections[3])})
    with pytest.raises(ProtectionError, match="PROVENANCE_CHANGED"):
        check(doc, changed)
    with pytest.raises(ProtectionError, match="UNKNOWN_OPERATION_TARGET"):
        validate_operations(
            OriginalDocument(document=doc),
            doc,
            batch(
                doc,
                FormatIntent(
                    operation="format", target_id="missing", changes=StyleDelta(font_size_pt=14.0)
                ),
            ),
            mode="B",
        )
