from dataclasses import replace
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pymupdf as fitz
import pytest

from experiments.document_feasibility.extract_docx import extract_docx, validate_archive
from experiments.document_feasibility.extract_pdf import extract_pdf
from experiments.document_feasibility.guards import apply_edit, validate_protected
from experiments.document_feasibility.models import DocumentError, Limits
from experiments.document_feasibility.reconstruct import to_html

from .test_unit import edit_for

pytestmark = pytest.mark.security


@pytest.mark.parametrize(
    "overrides,reason",
    [
        ({"approved": False}, "APPROVAL_REQUIRED"),
        ({"revision": 0}, "STALE_REVISION"),
        ({"baseline_hash": "forged"}, "STALE_REVISION"),
        ({"target": "missing"}, "INVALID_TARGET"),
        ({"confirmed": False}, "SKILL_CONFIRMATION_REQUIRED"),
        ({"text": ""}, "INVALID_SKILL"),
        ({"text": "Docker\nKubernetes"}, "INVALID_SKILL"),
        ({"text": "Docker, AWS"}, "INVALID_SKILL"),
        ({"operation": "delete_experience"}, "INVALID_OPERATION"),
        ({"target": "b0004"}, "PROTECTED_HEADING"),
        ({"target": "b0007"}, "PROTECTED_TARGET"),
        ({"target": "b0007", "operation": "replace_summary"}, "PROTECTED_TARGET"),
    ],
)
def test_edit_authorization(basic, overrides, reason):
    digest = basic.digest
    with pytest.raises(DocumentError, match=reason):
        apply_edit(basic, edit_for(basic, **overrides))
    assert basic.digest == digest


def test_empty_summary(basic):
    with pytest.raises(DocumentError, match="EMPTY_SUMMARY"):
        apply_edit(basic, edit_for(basic, "summary", text=" "))


def test_protected_content_tamper(basic):
    tampered = replace(basic, blocks=basic.blocks[:-1])
    with pytest.raises(DocumentError, match="PROTECTED_CONTENT_CHANGED"):
        validate_protected(basic, tampered)


def test_html_injection_escaped(basic):
    attack = '<img src="https://example.test/steal"><script>alert(1)</script>'
    updated = apply_edit(basic, edit_for(basic, "summary", text=attack))
    html = to_html(updated)
    assert "<img" not in html and "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "default-src 'none'" in html


@pytest.mark.parametrize("suffix", ["pdf", "docx"])
@pytest.mark.parametrize("data", [b"", b"fake document", b"%PDF-1.7 corrupt", b"PK\x03\x04corrupt"])
def test_invalid_signature_structure(tmp_path, suffix, data):
    path = tmp_path / f"invalid.{suffix}"
    path.write_bytes(data)
    assert (extract_pdf if suffix == "pdf" else extract_docx)(path).status == "invalid"


def test_file_and_page_limits(corpus):
    root, _ = corpus
    assert extract_pdf(root / "single_01.pdf", Limits(file_bytes=1)).status == "invalid"
    assert extract_docx(root / "table_01.docx", Limits(file_bytes=1)).status == "invalid"
    assert extract_pdf(root / "multi_pdf_01.pdf", Limits(pages=1)).status == "invalid"
    assert extract_docx(root / "multi_docx_01.docx", Limits(pages=1)).status == "unsupported"


def test_encrypted_pdf(corpus, tmp_path):
    root, _ = corpus
    with fitz.open(root / "single_01.pdf") as doc:
        path = tmp_path / "locked.pdf"
        doc.save(path, encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="user")
    assert extract_pdf(path).reasons == ("ENCRYPTED_INPUT",)


def zip_bytes(entries, compression=0):
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=compression) as archive:
        for name, content in entries:
            archive.writestr(name, content)
    return buffer.getvalue()


@pytest.mark.parametrize(
    "data,limits",
    [
        (zip_bytes([("a", "1"), ("b", "2")]), Limits(zip_entries=1)),
        (zip_bytes([("a", "123456")]), Limits(expanded_bytes=2)),
        (zip_bytes([("a", "0" * 100000)], ZIP_DEFLATED), Limits(expansion_ratio=2)),
        (zip_bytes([("a.xml", '<!DOCTYPE d [<!ENTITY x "secret">]><d/>')]), Limits()),
        (zip_bytes([("a", "1")]), Limits()),
    ],
)
def test_archive_security(data, limits):
    with pytest.raises(DocumentError):
        validate_archive(data, limits)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
def test_entity_encoding_bypass(encoding):
    xml = (
        '<?xml version="1.0" encoding="'
        + encoding
        + '"?><!DOCTYPE d [<!ENTITY x "secret">]><d>&x;</d>'
    )
    with pytest.raises(DocumentError, match="XML entities forbidden"):
        validate_archive(zip_bytes([("word/document.xml", xml.encode(encoding))]), Limits())


def test_malformed_xml_is_invalid(tmp_path):
    path = tmp_path / "bad.docx"
    path.write_bytes(zip_bytes([("word/document.xml", "<broken")]))
    assert extract_docx(path).status == "invalid"


def test_duplicate_archive_members():
    with pytest.warns(UserWarning, match="Duplicate name"):
        data = zip_bytes([("word/document.xml", "<d/>"), ("word/document.xml", "<d/>")])
    with pytest.raises(DocumentError, match="duplicate archive"):
        validate_archive(data, Limits())


@pytest.mark.parametrize(
    "color", ["000000; background:url(https://example.test)", '"/><script>', "fff"]
)
def test_css_injection_metadata(basic, color):
    with pytest.raises(DocumentError, match="INVALID_STYLE_METADATA"):
        to_html(replace(basic, blocks=(replace(basic.blocks[0], color=color),) + basic.blocks[1:]))


def test_nonfinite_layout(basic):
    with pytest.raises(DocumentError, match="INVALID_LAYOUT_METADATA"):
        to_html(replace(basic, pages=(replace(basic.pages[0], width=float("nan")),)))


def test_unknown_sections_protected(basic):
    unknown = basic.blocks[0]
    with pytest.raises(DocumentError, match="PROTECTED_TARGET"):
        apply_edit(basic, edit_for(basic, target=unknown.id))
