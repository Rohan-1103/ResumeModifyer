import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.cdm.baseline import (
    CDMRevisionConflict,
    OriginalDocument,
    advance_revision,
    protected_digest,
    stable_node_id,
)
from app.cdm.codec import CDMValidationError, document_data, dump_document, load_document
from app.cdm.models import Document, SourceReference

pytestmark = pytest.mark.unit
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/cdm"


@pytest.fixture
def payload():
    return json.loads((FIXTURES / "pdf.json").read_text(encoding="utf-8"))


def assign(data, path, value):
    for part in path[:-1]:
        data = data[part]
    data[path[-1]] = value


@pytest.mark.parametrize("kind", ["pdf", "docx"])
def test_U05_T01_T08_independent_producers_and_roundtrip(kind):
    document = load_document((FIXTURES / f"{kind}.json").read_bytes())
    assert document.source_format == kind
    assert load_document(dump_document(document)) == document
    assert load_document(document_data(document)) == document
    assert dump_document(document) == dump_document(load_document(dump_document(document)))
    assert json.loads(dump_document(document))["styles"]["body"]["font_family"]


@pytest.mark.parametrize(
    "field",
    [
        "schema_version",
        "document_id",
        "source_format",
        "source_sha256",
        "revision",
        "layout",
        "styles",
        "sections",
    ],
)
def test_U05_T02_missing_fields(payload, field):
    del payload[field]
    with pytest.raises(CDMValidationError) as error:
        load_document(payload)
    assert error.value.code == "INVALID_CDM" and error.value.issues


@pytest.mark.parametrize(
    "path",
    [
        ("sections", 1, "section_id"),
        ("sections", 3, "blocks", 0, "rows", 0, "cells", 1, "cell_id"),
        ("sections", 2, "blocks", 0, "runs", 0, "run_id"),
    ],
)
def test_U05_T03_global_duplicate_IDs(payload, path):
    assign(payload, path, "sec_summary")
    with pytest.raises(CDMValidationError):
        load_document(payload)


@pytest.mark.parametrize(
    "path",
    [
        ("default_style_ref",),
        ("sections", 0, "style_ref"),
        ("sections", 0, "blocks", 0, "style_ref"),
        ("sections", 2, "blocks", 0, "runs", 0, "style_ref"),
        ("sections", 3, "blocks", 0, "rows", 0, "cells", 1, "style_ref"),
    ],
)
def test_U05_T04_dangling_style_reference(payload, path):
    assign(payload, path, "missing_style")
    with pytest.raises(CDMValidationError):
        load_document(payload)


@pytest.mark.parametrize(
    "path,value",
    [
        (("layout", "pages", 0, "width_pt"), 0),
        (("layout", "pages", 0, "height_pt"), -1),
        (("layout", "pages", 0, "orientation"), "landscape"),
        (("layout", "pages", 0, "margins_pt", "left"), 600),
        (("layout", "pages", 0, "page_number"), 2),
        (("layout", "pages", 0, "width_pt"), 700),
        (("layout", "pages", 0, "rotation_degrees"), False),
        (("layout", "pages", 0, "columns", 0, "bbox", "x1"), 900),
        (("layout", "pages", 0, "columns", 0, "bbox", "x1"), 30),
    ],
)
def test_U05_T05_invalid_geometry(payload, path, value):
    assign(payload, path, value)
    with pytest.raises(CDMValidationError):
        load_document(payload)


def test_U05_T06_nested_table_span_and_block_types(payload):
    document = load_document(payload)
    outer = document.sections[3].blocks[0]
    assert outer.type == "table"
    assert outer.rows[0].cells[0].row_span == 2
    nested = outer.rows[0].cells[1].blocks[0]
    assert nested.type == "table" and nested.rows[0].cells[0].blocks[0].type == "paragraph"
    assert outer.rows[1].cells[0].blocks[0].type == "list"
    dumped = document_data(document)
    assert dumped["sections"][3]["blocks"][0] == payload["sections"][3]["blocks"][0]
    assert {b.type for s in document.sections for b in s.blocks} >= {
        "table",
        "paragraph",
        "page_break",
        "section_break",
        "image",
    }


def test_U05_T07_unicode_and_whitespace_exact(payload):
    text = "  Résumé e\u0301 中文 हिन्दी العربية \U0001f680\t\n\r\n"
    payload["sections"][0]["blocks"][0]["text"] = text
    document = load_document(payload)
    assert load_document(dump_document(document)).sections[0].blocks[0].text == text
    assert text.encode("utf-8") in dump_document(document).replace("\\t", "\t").replace(
        "\\n", "\n"
    ).replace("\\r", "\r").encode("utf-8")


@pytest.mark.parametrize("version", ["2.0", "u00-1", 1.0, None])
def test_U05_T09_unknown_schema_explicit(payload, version):
    payload["schema_version"] = version
    with pytest.raises(CDMValidationError) as error:
        load_document(payload)
    assert error.value.code == "UNSUPPORTED_SCHEMA_VERSION"


def test_U05_T10_deep_immutable_baseline_and_detached_copy(payload):
    document = load_document(payload)
    baseline = OriginalDocument(document=document)
    original = baseline.canonical_json
    with pytest.raises(ValidationError):
        baseline.document.revision = 2
    with pytest.raises(ValidationError):
        baseline.document.sections[0].blocks[0].text = "tampered"
    with pytest.raises(TypeError):
        baseline.document.styles["body"] = baseline.document.styles["heading"]
    with pytest.raises(ValidationError):
        baseline.document.styles["body"].font_family = "tampered"
    with pytest.raises(AttributeError):
        baseline.document.sections.append(document.sections[0])
    with pytest.raises(ValidationError):
        baseline.document = advance_revision(document, 1)
    detached = document_data(baseline.working_copy())
    detached["sections"][0]["blocks"][0]["text"] = "new candidate"
    assert baseline.canonical_json == original
    payload["sections"][0]["blocks"][0]["text"] = "input mutation"
    assert baseline.canonical_json == original
    assert baseline.digest == OriginalDocument(document=load_document(original)).digest
    with pytest.raises(ValidationError):
        OriginalDocument(document=advance_revision(document, 1))


def test_model_copy_validates_and_detaches(payload):
    document = load_document(payload)
    with pytest.raises(ValidationError):
        document.model_copy(update={"revision": 0})
    with pytest.raises(ValidationError):
        document.model_copy(update={"default_style_ref": "missing"})
    copied = document.model_copy(deep=True)
    assert copied == document and copied is not document
    assert copied.styles is not document.styles


@pytest.mark.parametrize(
    "path,value",
    [
        (("revision",), True),
        (("revision",), 0),
        (("extraction_confidence",), 1.1),
        (("extraction_confidence",), float("nan")),
        (("styles", "body", "font_size_pt"), float("inf")),
        (("styles", "body", "font_weight"), True),
        (("sections", 0, "blocks", 0, "text"), "bad\x00text"),
        (("sections", 0, "blocks", 0, "text"), "bad\ud800text"),
        (("sections", 0, "blocks", 0, "type"), "script"),
        (("sections", 2, "content_protected"), False),
    ],
)
def test_invalid_scalar_and_protection_inputs(payload, path, value):
    assign(payload, path, value)
    with pytest.raises(CDMValidationError):
        load_document(payload)


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "data:text/plain,x",
        "file:///secret",
        "ftp://example.test",
        "https://user:password@example.test",
        "https://example.test:bad",
        "https://example.test/a b",
    ],
)
def test_unsafe_hyperlinks_rejected(payload, url):
    payload["sections"][2]["blocks"][0]["runs"][1]["link"] = {"url": url}
    with pytest.raises(CDMValidationError):
        load_document(payload)


def test_canonical_map_order_and_no_content_in_errors(payload):
    document = load_document(payload)
    payload["styles"] = dict(reversed(list(payload["styles"].items())))
    assert dump_document(load_document(payload)) == dump_document(document)
    payload["sections"][0]["blocks"][0]["private-resume-text"] = "confidential-personal-data"
    with pytest.raises(CDMValidationError) as error:
        load_document(payload)
    assert "confidential-personal-data" not in repr(error.value.issues) + str(error.value)
    assert "private-resume-text" not in repr(error.value.issues)


def test_revision_and_stable_identifiers(payload):
    document = load_document(payload)
    next_document = advance_revision(document, 1)
    assert next_document.revision == 2 and document.revision == 1
    assert document_data(next_document) | {"revision": 1} == document_data(document)
    assert protected_digest(next_document) == protected_digest(document)
    for revision in [0, 2, True]:
        with pytest.raises(CDMRevisionConflict):
            advance_revision(document, revision)
    with pytest.raises(CDMValidationError):
        advance_revision(document.model_copy(update={"revision": 2_147_483_647}), 2_147_483_647)
    source = SourceReference(page=1)
    assert stable_node_id(
        document.document_id, "block", source.model_copy(update={"confidence": 0.5})
    ) == stable_node_id(document.document_id, "block", source)
    assert stable_node_id(document.document_id, "block", source) == stable_node_id(
        document.document_id, "block", source
    )
    assert stable_node_id(document.document_id, "block", source, 1) != stable_node_id(
        document.document_id, "block", source
    )
    with pytest.raises(CDMValidationError):
        stable_node_id(document.document_id, "../unsafe", source)


def test_schema_artifact_matches_runtime():
    path = (
        Path(__file__).resolve().parents[3]
        / "specs/units/U05-canonical-document-model/contracts/cdm-1.0.schema.json"
    )
    assert json.loads(path.read_text(encoding="utf-8")) == Document.model_json_schema()
