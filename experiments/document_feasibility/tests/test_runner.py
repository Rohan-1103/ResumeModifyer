import json

import pytest

from experiments.document_feasibility.run import exercise


@pytest.mark.integration
def test_full_fixture_evidence(corpus, tmp_path, monkeypatch):
    root, entries = corpus
    entry = next(e for e in entries if e["id"] == "single_01")
    output = tmp_path / "corpus"
    result = exercise(entry, root, output)
    assert result["extraction_text_exact"] and result["working_protected_exact"]
    assert not result["errors"]
    assert result["final_support"] == "automated_gates_passed_visual_review_pending"
    assert len(result["exports"]) == 4
    assert (output / entry["id"] / "working.json").is_file()
    (output / "results.json").write_text(json.dumps([result]), encoding="utf-8")
    from experiments.document_feasibility import refresh_measurements

    monkeypatch.setattr(refresh_measurements, "ARTIFACTS", tmp_path)
    updated = refresh_measurements.refresh()
    assert updated[0]["exports"]["baseline_pdf"]["reinspection"]["text_valid"]


@pytest.mark.unit
def test_unsupported_fixture_never_exports(corpus, tmp_path):
    root, entries = corpus
    entry = next(e for e in entries if e["id"] == "scan_01")
    result = exercise(entry, root, tmp_path)
    assert result["reasons"] == ("OCR_REQUIRED",)
    assert result["exports"] == {} and result["final_support"] == "unsupported"
