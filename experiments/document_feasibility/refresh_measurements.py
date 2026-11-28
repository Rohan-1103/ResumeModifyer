"""Reinspect saved exports after validator fixes, without regenerating their content."""

import json

from .export_pdf import validate_pdf
from .guards import validate_protected
from .measure import compare
from .models import CDM, DocumentError
from .run import ARTIFACTS
from .validation import validate_source


def refresh() -> list[dict]:
    root = ARTIFACTS / "corpus"
    results = json.loads((root / "results.json").read_text(encoding="utf-8"))
    for index, result in enumerate(results):
        directory = root / result["id"]
        fresh = directory / "result.json"
        if fresh.is_file():
            result = json.loads(fresh.read_text(encoding="utf-8"))
            results[index] = result
        if result["extraction"] != "supported":
            continue
        original = CDM.load(directory / "original.json")
        working = CDM.load(directory / "working.json")
        validate_source(original)
        validate_source(working)
        validate_protected(original, working)
        result["historical_validation_errors"] = result.get("errors", [])
        result["errors"] = []
        reference = (
            directory / "source-word.pdf" if original.source_format == "docx" else original.source
        )
        for version, doc in [("baseline", original), ("modified", working)]:
            for fmt in ("pdf", "docx"):
                evidence = result["exports"].get(f"{version}_{fmt}", {})
                rendered = directory / (
                    f"{version}-word.pdf" if fmt == "docx" else f"{version}.pdf"
                )
                if not rendered.exists():
                    result["errors"].append(f"{version}_{fmt}: no rendered candidate")
                    continue
                try:
                    evidence["reinspection"] = validate_pdf(doc, rendered)
                    evidence.pop("failure", None)
                    if version == "baseline":
                        from pathlib import Path

                        evidence["fidelity"] = compare(
                            Path(reference),
                            rendered,
                            directory / f"compare-{fmt}",
                            3 if result["family"] == "single" else 4,
                        )
                except DocumentError as exc:
                    evidence["failure"] = str(exc)
                    result["errors"].append(f"{version}_{fmt}: {exc}")
        passed = not result["errors"] and all(
            result["exports"].get(f"baseline_{fmt}", {}).get("fidelity", {}).get("passed", False)
            for fmt in ("pdf", "docx")
        )
        result["final_support"] = (
            "automated_gates_passed_visual_review_pending" if passed else "unsupported"
        )
        (directory / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (root / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    refresh()
