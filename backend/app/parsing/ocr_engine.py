"""Offline Tesseract adapter; only invoked inside the memory/time-capped worker."""

import json
import math
import os
from hashlib import sha256
from pathlib import Path

from app.cdm.models import BoundingBox
from app.parsing.ocr_contracts import OCRLimits, OCRWord

MODEL = json.loads((Path(__file__).resolve().parents[2] / "ocr-models.json").read_text())["eng"]
TSV_HEADER = (
    "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
)


class OCRUnavailable(Exception):
    pass


class OCRTimeout(Exception):
    pass


class InvalidOCR(Exception):
    pass


class OCRResourceLimit(Exception):
    pass


def parse_tsv(raw: str, width: int, height: int, limits: OCRLimits) -> tuple[OCRWord, ...]:
    if len(raw.encode("utf-8")) > 8 * 1024 * 1024:
        raise OCRResourceLimit
    rows = raw.splitlines()
    if not rows or rows[0] != (
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop"
        "\twidth\theight\tconf\ttext"
    ):
        raise InvalidOCR
    words: list[OCRWord] = []
    characters = 0
    for row in rows[1:]:
        fields = row.split("\t", 11)
        if len(fields) != 12:
            raise InvalidOCR
        if fields[0] != "5":
            continue
        text = fields[11]
        if not text.strip():
            continue
        x, y, w, h = (int(v) for v in fields[6:10])
        confidence = float(fields[10])
        if (
            not math.isfinite(confidence)
            or not 0 <= confidence <= 100
            or x + w > width
            or y + h > height
        ):
            raise InvalidOCR
        characters += len(text)
        if len(words) >= limits.max_words or characters > limits.max_characters:
            raise OCRResourceLimit
        words.append(
            OCRWord(
                text=text,
                bbox=BoundingBox(x0=float(x), y0=float(y), x1=float(x + w), y1=float(y + h)),
                confidence=confidence / 100,
                block=int(fields[2]),
                paragraph=int(fields[3]),
                line=int(fields[4]),
                order=int(fields[5]),
            )
        )
    return tuple(words)


def recognize(image: Path, width: int, height: int, limits: OCRLimits) -> tuple[OCRWord, ...]:
    model = limits.tessdata_path / "eng.traineddata"
    try:
        if (
            model.stat().st_size > 5 * 1024 * 1024
            or sha256(model.read_bytes()).hexdigest() != MODEL["sha256"]
        ):
            raise OCRUnavailable
        import tesserocr

        with tesserocr.PyTessBaseAPI(
            path=str(limits.tessdata_path.resolve()),
            lang=limits.language,
            oem=tesserocr.OEM.LSTM_ONLY,
            psm=tesserocr.PSM.AUTO,
        ) as api:
            api.SetVariable("debug_file", os.devnull)
            api.SetImageFile(str(image))
            if not api.Recognize(timeout=max(1, int(limits.page_timeout_seconds * 1000))):
                raise OCRTimeout
            raw = api.GetTSVText(0)
    except (OSError, ImportError, RuntimeError):
        raise OCRUnavailable from None
    # TessBaseAPI returns rows only; the CLI's TSV renderer adds this header separately.
    return parse_tsv(TSV_HEADER + "\n" + raw, width, height, limits)
