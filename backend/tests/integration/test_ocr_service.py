from uuid import uuid4

import pytest

from app.parsing.service import parse_pdf_with_ocr

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_real_clear_scan_and_word_confidence(tmp_path, scanned_pdf, ocr_limits):
    result = await parse_pdf_with_ocr(scanned_pdf(), uuid4(), tmp_path, ocr_limits)
    assert result.status == "needs_review", result.reasons
    assert result.document is None and result.candidate is not None
    text = " ".join(w.text for w in result.pages[0].words)
    assert "SYNTHETIC RESUME" in text and "Python SQL Engineering" in text
    assert result.pages[0].confidence > 0.8
    assert all(0 <= w.confidence <= 1 for w in result.pages[0].words)
    assert list(tmp_path.iterdir()) == []


async def test_real_mixed_scan(tmp_path, scanned_pdf, ocr_limits):
    result = await parse_pdf_with_ocr(
        scanned_pdf(("native", "scan")), uuid4(), tmp_path, ocr_limits
    )
    assert [p.status for p in result.pages][:1] == ["native"]
    assert result.pages[1].words and result.document is None
    assert result.candidate.sections[0].blocks[0].text == "SYNTHETIC RESUME"
    assert list(tmp_path.iterdir()) == []


async def test_real_blank_and_disabled(tmp_path, scanned_pdf, ocr_limits):
    result = await parse_pdf_with_ocr(scanned_pdf(("blank",)), uuid4(), tmp_path, ocr_limits)
    assert result.status == "empty" and result.pages[0].status == "empty"
    result = await parse_pdf_with_ocr(
        scanned_pdf(), uuid4(), tmp_path, ocr_limits.model_copy(update={"enabled": False})
    )
    assert result.status == "unsupported" and result.reasons == ("OCR_DISABLED",)
    assert list(tmp_path.iterdir()) == []


async def test_real_outer_timeout_cleanup(tmp_path, scanned_pdf, ocr_limits):
    result = await parse_pdf_with_ocr(
        scanned_pdf(), uuid4(), tmp_path, ocr_limits.model_copy(update={"timeout_seconds": 0.001})
    )
    assert result.reasons == ("PROCESSING_TIMEOUT",)
    assert list(tmp_path.iterdir()) == []


async def test_real_rotated_scan_is_never_verified(tmp_path, scanned_pdf, ocr_limits):
    result = await parse_pdf_with_ocr(scanned_pdf(rotate=90), uuid4(), tmp_path, ocr_limits)
    assert result.status == "needs_review", result.reasons
    assert "ROTATION_REVIEW_REQUIRED" in result.reasons and result.document is None
    assert list(tmp_path.iterdir()) == []
