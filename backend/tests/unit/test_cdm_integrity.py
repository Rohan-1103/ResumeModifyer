import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.cdm.baseline import OriginalDocument, protected_digest
from app.cdm.codec import CDMValidationError, document_data, dump_document, load_document
from app.cdm.models import Document, Link, SourceReference

pytestmark = pytest.mark.unit


@pytest.fixture
def payload():
    return json.loads(
        (Path(__file__).resolve().parents[1] / "fixtures/cdm/pdf.json").read_text(encoding="utf-8")
    )


def test_public_loader_resource_and_JSON_boundaries(payload):
    for data, code in [
        ('{"schema_version":"1.0","schema_version":"1.0"}', "DUPLICATE_JSON_KEY"),
        ('{"revision":NaN}', "INVALID_CDM"),
        ("[]", "INVALID_CDM"),
        (b"\xff", "INVALID_CDM"),
        ("[" * 1100 + "]" * 1100, "CDM_LIMIT_EXCEEDED"),
        (" " * (10 * 1024 * 1024 + 1), "CDM_LIMIT_EXCEEDED"),
    ]:
        with pytest.raises(CDMValidationError) as error:
            load_document(data)
        assert error.value.code == code
    payload["extra"] = [0] * 10_001
    with pytest.raises(CDMValidationError) as error:
        load_document(payload)
    assert error.value.code == "CDM_LIMIT_EXCEEDED"


def test_python_depth_unordered_and_non_JSON_values(payload):
    for value in [{"unordered"}, (x for x in [1]), {1: "bad"}]:
        bad = {**payload, "extra": value}
        with pytest.raises(CDMValidationError):
            load_document(bad)
    nested = {}
    item = nested
    for _ in range(70):
        item["child"] = {}
        item = item["child"]
    with pytest.raises(CDMValidationError) as error:
        load_document({**payload, "extra": nested})
    assert error.value.code == "CDM_LIMIT_EXCEEDED"
    with pytest.raises(ValidationError):
        Document.model_validate({**payload, "sections": set()})


def test_wire_budget_counts_escaped_UTF8(payload):
    # Each raw string is below its field bound; wire escaping pushes the whole document over 10 MiB.
    payload["sections"][0]["blocks"] = [
        {"block_id": f"large_{i}", "type": "paragraph", "text": "\n" * 100_000} for i in range(54)
    ]
    with pytest.raises(CDMValidationError) as error:
        load_document(payload)
    assert error.value.code == "CDM_LIMIT_EXCEEDED"


@pytest.mark.parametrize(
    "change",
    [
        "asset",
        "evidence",
        "link",
        "section",
        "warning",
        "lock",
        "column",
        "page",
        "bbox",
        "source_format",
    ],
)
def test_dangling_source_and_node_references(payload, change):
    if change == "asset":
        payload["sections"][4]["blocks"][0]["asset_id"] = "missing_asset"
    elif change == "evidence":
        payload["sections"][2]["blocks"][0]["evidence_ids"] = ["missing_evidence"]
    elif change == "link":
        payload["sections"][2]["blocks"][0]["runs"][1]["link"] = {"target_id": "missing_anchor"}
    elif change == "section":
        payload["sections"][3]["blocks"][2]["target_section_id"] = "missing_section"
    elif change == "warning":
        payload["warnings"] = [{"code": "LAYOUT_REVIEW_REQUIRED", "target_id": "missing"}]
    elif change == "lock":
        payload["protection"]["additional_locked_section_ids"] = ["missing_section"]
    elif change == "column":
        payload["evidence"][0]["source_reference"]["column_id"] = "missing_column"
    elif change == "page":
        payload["evidence"][0]["source_reference"]["page"] = 2
    elif change == "bbox":
        payload["evidence"][0]["source_reference"]["bbox"]["x1"] = 999
    elif change == "source_format":
        payload["evidence"][0]["source_reference"]["part"] = "word/document.xml"
    with pytest.raises(CDMValidationError):
        load_document(payload)


@pytest.mark.parametrize("change", ["outside_span", "overlap", "hole", "order"])
def test_invalid_nested_table_grids(payload, change):
    table = payload["sections"][3]["blocks"][0]
    if change == "outside_span":
        table["rows"][0]["cells"][0]["row_span"] = 3
    elif change == "overlap":
        table["rows"][1]["cells"][0]["column"] = 0
    elif change == "hole":
        table["rows"][1]["cells"] = []
    elif change == "order":
        table["rows"][0]["cells"].reverse()
    with pytest.raises(CDMValidationError):
        load_document(payload)


@pytest.mark.parametrize(
    "values",
    [
        {},
        {"page": 1, "node_path": [0]},
        {"part": "../private.xml"},
        {"part": "https://example.test"},
        {"part": "word\\document.xml"},
        {"part": "word/document.xml", "bbox": {"x0": 0, "y0": 0, "x1": 1, "y1": 1}},
    ],
)
def test_invalid_source_location(values):
    with pytest.raises(ValidationError):
        SourceReference(**values)


def test_explicit_unknown_layout_font_and_pagination_warnings(payload):
    for update, warning in [
        ({"layout_status": "unsupported"}, "UNSUPPORTED_LAYOUT"),
        (
            {"styles": {**payload["styles"], "body": {"font_family": None, "font_size_pt": 10}}},
            "FONT_UNAVAILABLE",
        ),
    ]:
        value = {**payload, **update}
        with pytest.raises(CDMValidationError):
            load_document(value)
        value["warnings"] = [*payload["warnings"], {"code": warning}]
        assert load_document(value)
    docx = json.loads(
        (Path(__file__).resolve().parents[1] / "fixtures/cdm/docx.json").read_text(encoding="utf-8")
    )
    docx["warnings"] = []
    with pytest.raises(CDMValidationError):
        load_document(docx)
    payload["layout"]["page_count_verified"] = False
    with pytest.raises(CDMValidationError):
        load_document(payload)


def test_protected_content_hash_exactness_and_format_independence(payload):
    document = load_document(payload)
    protected = protected_digest(document)
    styled = document_data(document)
    styled["styles"]["body"]["font_size_pt"] = 11
    styled["sections"][4]["blocks"][0]["width_pt"] = 100
    assert protected_digest(load_document(styled)) == protected
    summary = document_data(document)
    summary["sections"][0]["blocks"][0]["text"] = "Different editable candidate"
    assert protected_digest(load_document(summary)) == protected
    for change in ["text", "link", "table", "list", "asset", "image", "break"]:
        data = document_data(document)
        experience = data["sections"][2]["blocks"][0]
        if change == "text":
            experience["runs"][0]["text"] = "Changed experience. "
            experience["text"] = "".join(r["text"] for r in experience["runs"])
        elif change == "link":
            experience["runs"][1]["link"]["url"] = "https://example.test/changed"
        elif change == "table":
            data["sections"][3]["blocks"][0]["rows"][0]["cells"][0]["blocks"][0]["text"] = (
                "Changed degree"
            )
        elif change == "list":
            data["sections"][3]["blocks"][0]["rows"][1]["cells"][0]["blocks"][0]["ordered"] = False
        elif change == "asset":
            data["assets"][0]["sha256"] = "f" * 64
        elif change == "image":
            data["sections"][4]["blocks"][0]["alt_text"] = "Changed alt text"
        elif change == "break":
            data["sections"][3]["blocks"][2]["break_kind"] = "continuous"
        assert protected_digest(load_document(data)) != protected
    locked = document_data(document)
    locked["protection"]["additional_locked_section_ids"] = ["sec_skills"]
    original = protected_digest(load_document(locked))
    locked["sections"][1]["categories"][0]["skills"].append("Rust")
    assert protected_digest(load_document(locked)) != original


def test_format_split_links_does_not_change_protected_content(payload):
    document = load_document(payload)
    value = document_data(document)
    paragraph = value["sections"][2]["blocks"][0]
    linked = paragraph["runs"].pop()
    paragraph["runs"].extend(
        [
            {**linked, "run_id": "run_link_1", "text": "See "},
            {**linked, "run_id": "run_link_2", "text": "project"},
        ]
    )
    assert protected_digest(load_document(value)) == protected_digest(document)
    value["sections"][2]["blocks"][0]["runs"][0]["link"] = {"target_id": "sec_summary"}
    assert protected_digest(load_document(value)) != protected_digest(document)


def test_invalid_unsafe_construct_is_revalidated(payload):
    unsafe = Document.model_construct(**{**payload, "revision": 0})
    with pytest.raises(CDMValidationError):
        document_data(unsafe)
    with pytest.raises(ValidationError):
        OriginalDocument(document=load_document(payload)).model_copy(update={"document": unsafe})


def test_link_and_section_boundary_require_valid_single_destination(payload):
    for value in [{}, {"url": "https://example.test", "target_id": "sec_summary"}]:
        with pytest.raises(ValidationError):
            Link(**value)
    payload["sections"][3]["blocks"][2]["target_section_id"] = "sec_summary"
    with pytest.raises(CDMValidationError):
        load_document(payload)


def test_signed_zero_has_one_canonical_spelling(payload):
    document = load_document(payload)
    payload["styles"]["body"]["first_line_indent_pt"] = -0.0
    assert dump_document(load_document(payload)) == dump_document(document)
