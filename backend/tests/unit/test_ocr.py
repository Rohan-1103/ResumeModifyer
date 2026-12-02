from hashlib import sha256
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.cdm.baseline import OriginalDocument
from app.cdm.codec import dump_document, load_document
from app.cdm.models import BoundingBox, Paragraph
from app.parsing import ocr
from app.parsing.ocr_contracts import OCRLimits, OCRResult, OCRWord
from app.parsing.ocr_engine import InvalidOCR, OCRResourceLimit, OCRTimeout, OCRUnavailable

pytestmark = pytest.mark.unit
IDENTITY = UUID(int=8)
DEFAULT_LIMITS = OCRLimits()


def word(confidence=0.96, text="Synthetic"):
    return OCRWord(
        text=text,
        bbox=BoundingBox(x0=50.0, y0=80.0, x1=180.0, y1=110.0),
        confidence=confidence,
        block=1,
        paragraph=1,
        line=1,
        order=1,
    )


def recover(tmp_path, source, limits=DEFAULT_LIMITS):
    path = tmp_path / "source.pdf"
    path.write_bytes(source)
    result = ocr.recover_pdf(path, IDENTITY, limits)
    assert path.read_bytes() == source
    assert not list(tmp_path.glob("ocr-*"))
    return result


def test_U08_T01_scan_candidate_and_coordinates(tmp_path, scanned_pdf, monkeypatch):
    monkeypatch.setattr(ocr, "recognize", lambda *args: (word(),))
    source = scanned_pdf()
    result = recover(tmp_path, source)
    assert result.status == "needs_review" and result.document is None
    assert result.pages[0].status == "ocr" and result.pages[0].confidence == pytest.approx(0.96)
    assert result.candidate.source_sha256 == sha256(source).hexdigest()
    p = result.candidate.sections[0].blocks[0]
    assert isinstance(p, Paragraph) and p.text == "Synthetic"
    assert p.source_reference.page == 1 and p.runs[0].source_reference.confidence == 0.96
    assert p.source_reference.bbox.x1 < 180
    assert all(s.content_protected for s in result.candidate.sections)
    assert load_document(dump_document(result.candidate)) == result.candidate
    assert dump_document(recover(tmp_path, source).candidate) == dump_document(result.candidate)


def test_U08_T02_low_confidence_never_original(tmp_path, scanned_pdf, monkeypatch):
    monkeypatch.setattr(ocr, "recognize", lambda *args: (word(0.2),))
    result = recover(tmp_path, scanned_pdf())
    assert result.status == "needs_review" and result.pages[0].status == "low_confidence"
    assert "LOW_OCR_CONFIDENCE" in result.reasons and result.document is None
    assert result.candidate.extraction_confidence == 0.2
    with pytest.raises(ValidationError):
        OriginalDocument(document=result.document)
    with pytest.raises(ValidationError):
        result.model_copy(update={"document": result.candidate})


def test_U08_T03_rotated_flagged(tmp_path, scanned_pdf, monkeypatch):
    monkeypatch.setattr(ocr, "recognize", lambda *args: (word(),))
    result = recover(tmp_path, scanned_pdf(rotate=90))
    assert "ROTATION_REVIEW_REQUIRED" in result.reasons
    assert "ORIENTATION_UNVERIFIED" in result.reasons
    assert result.pages[0].rotation_degrees == 90 and result.document is None


def test_U08_T04_blank_page(tmp_path, scanned_pdf, monkeypatch):
    def forbidden(*args):
        raise AssertionError("Blank page must not invoke Tesseract")

    monkeypatch.setattr(ocr, "recognize", forbidden)
    result = recover(tmp_path, scanned_pdf(("blank",)))
    assert result.status == "empty" and result.pages[0].status == "empty"
    assert result.document is result.candidate is None


def test_U08_T05_only_required_pages(tmp_path, scanned_pdf, monkeypatch):
    calls = []

    def recognize(path, width, height, limits):
        calls.append(path.name)
        return (word(),)

    monkeypatch.setattr(ocr, "recognize", recognize)
    result = recover(tmp_path, scanned_pdf(("native", "scan", "native")))
    assert calls == ["page_2.png"]
    assert [p.status for p in result.pages] == ["native", "ocr", "native"]
    assert result.candidate.sections[0].blocks[0].text == "SYNTHETIC RESUME"
    assert result.candidate.sections[2].blocks[0].text == "SYNTHETIC RESUME"


def test_U08_T06_timeout_and_U08_T08_cleanup(tmp_path, scanned_pdf, monkeypatch):
    def timeout(path, *args):
        assert path.is_file()
        raise OCRTimeout

    monkeypatch.setattr(ocr, "recognize", timeout)
    result = recover(tmp_path, scanned_pdf())
    assert result.status == "rejected" and result.reasons == ("OCR_TIMEOUT",)


def test_U08_T07_disabled(tmp_path, scanned_pdf):
    result = recover(tmp_path, scanned_pdf(), OCRLimits(enabled=False))
    assert result.status == "unsupported" and result.reasons == ("OCR_DISABLED",)
    native = recover(tmp_path, scanned_pdf(("native",)), OCRLimits(enabled=False))
    assert native.status == "parsed" and native.document is not None


@pytest.mark.parametrize(
    "exception,reason",
    [
        (OCRUnavailable, "OCR_UNAVAILABLE"),
        (InvalidOCR, "INVALID_OCR_OUTPUT"),
        (OCRResourceLimit, "RESOURCE_LIMIT"),
    ],
)
def test_errors_cleanup(tmp_path, scanned_pdf, monkeypatch, exception, reason):
    def fail(*args):
        raise exception

    monkeypatch.setattr(ocr, "recognize", fail)
    assert recover(tmp_path, scanned_pdf()).reasons == (reason,)


def test_nonblank_unreadable_is_not_empty(tmp_path, scanned_pdf, monkeypatch):
    monkeypatch.setattr(ocr, "recognize", lambda *args: ())
    result = recover(tmp_path, scanned_pdf())
    assert result.pages[0].status == "unreadable" and result.status == "needs_review"
    assert "UNREADABLE_PAGE" in result.reasons and result.document is None


def test_faint_visible_content_is_not_silently_empty(tmp_path, scanned_pdf, monkeypatch):
    calls = []

    def recognize(*args):
        calls.append(True)
        return ()

    monkeypatch.setattr(ocr, "recognize", recognize)
    result = recover(tmp_path, scanned_pdf(faint=True))
    assert calls and result.status == "needs_review"
    assert result.pages[0].status == "unreadable" and "EMPTY_PAGE" not in result.reasons


@pytest.mark.parametrize(
    "limits",
    [
        OCRLimits(max_bytes=1),
        OCRLimits(max_pages=1),
        OCRLimits(max_words=1),
        OCRLimits(max_characters=3),
    ],
)
def test_limits(tmp_path, scanned_pdf, monkeypatch, limits):
    monkeypatch.setattr(ocr, "recognize", lambda *args: (word(),))
    result = recover(tmp_path, scanned_pdf(("scan", "scan")), limits)
    assert result.status == "rejected" and result.document is result.candidate is None


def test_bounded_raster(tmp_path, scanned_pdf, monkeypatch):
    monkeypatch.setattr(ocr, "recognize", lambda *args: ())
    result = recover(tmp_path, scanned_pdf(), OCRLimits(max_pixels=50_000, max_dimension=512))
    page = result.pages[0]
    assert page.width_px * page.height_px <= 50_000
    assert max(page.width_px, page.height_px) <= 512


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "needs_review", "reasons": ["OCR_REVIEW_REQUIRED"]},
        {"status": "parsed"},
        {"status": "empty"},
    ],
)
def test_result_invariants(payload):
    with pytest.raises(ValidationError):
        OCRResult.model_validate(payload)
