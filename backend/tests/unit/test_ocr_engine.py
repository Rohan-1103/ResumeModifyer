from pathlib import Path
from unittest.mock import MagicMock

import pytest

from app.parsing import ocr_engine as engine
from app.parsing.ocr_contracts import OCRLimits

pytestmark = pytest.mark.unit
HEADER = (
    "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
)


def tsv(**changes):
    fields = ["5", "1", "1", "1", "1", "1", "10", "20", "80", "15", "96.5", "Résumé"]
    for index, value in changes.items():
        fields[int(index)] = str(value)
    return HEADER + "\n" + "\t".join(fields) + "\n"


def test_actual_confidence_scale_and_word_box():
    words = engine.parse_tsv(tsv(), 200, 300, OCRLimits())
    assert words[0].text == "Résumé" and words[0].confidence == 0.965
    assert words[0].bbox.x0 == 10 and words[0].bbox.x1 == 90


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "wrong header",
        HEADER + "\nbroken",
        tsv(**{"10": "nan"}),
        tsv(**{"10": "-1"}),
        tsv(**{"6": "190"}),
        tsv(**{"8": "-1"}),
        tsv(**{"2": "0"}),
    ],
)
def test_invalid_engine_output_fails_closed(raw):
    with pytest.raises((engine.InvalidOCR, ValueError)):
        engine.parse_tsv(raw, 200, 300, OCRLimits())


def test_word_and_character_limits():
    with pytest.raises(engine.OCRResourceLimit):
        engine.parse_tsv(tsv(), 200, 300, OCRLimits(max_characters=2))
    with pytest.raises(engine.OCRResourceLimit):
        engine.parse_tsv(tsv() + tsv().splitlines()[1], 200, 300, OCRLimits(max_words=1))
    with pytest.raises(engine.OCRResourceLimit):
        engine.parse_tsv("x" * (8 * 1024 * 1024 + 1), 200, 300, OCRLimits())


def test_empty_and_nonword_rows():
    assert engine.parse_tsv(tsv(**{"11": " "}), 200, 300, OCRLimits()) == ()
    assert engine.parse_tsv(tsv(**{"0": "4"}), 200, 300, OCRLimits()) == ()


def test_missing_and_wrong_models(tmp_path):
    limits = OCRLimits(tessdata_path=tmp_path)
    with pytest.raises(engine.OCRUnavailable):
        engine.recognize(tmp_path / "image.png", 200, 300, limits)
    (tmp_path / "eng.traineddata").write_bytes(b"wrong-model")
    with pytest.raises(engine.OCRUnavailable):
        engine.recognize(tmp_path / "image.png", 200, 300, limits)


@pytest.mark.parametrize("case", ["ok", "timeout", "failure"])
def test_tesseract_adapter_calls_and_timeout(ocr_limits, monkeypatch, case):
    import tesserocr

    api = MagicMock()
    api.__enter__.return_value = api
    api.Recognize.return_value = case != "timeout"
    api.GetTSVText.return_value = tsv().split("\n", 1)[1]
    if case == "failure":
        api.SetImageFile.side_effect = RuntimeError("sensitive-native-details")
    monkeypatch.setattr(tesserocr, "PyTessBaseAPI", lambda **kwargs: api)
    if case == "timeout":
        with pytest.raises(engine.OCRTimeout):
            engine.recognize(Path("image.png"), 200, 300, ocr_limits)
    elif case == "failure":
        with pytest.raises(engine.OCRUnavailable):
            engine.recognize(Path("image.png"), 200, 300, ocr_limits)
    else:
        assert engine.recognize(Path("image.png"), 200, 300, ocr_limits)[0].text == "Résumé"
        api.Recognize.assert_called_once_with(timeout=15000)
