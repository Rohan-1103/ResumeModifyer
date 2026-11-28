"""Reproducible corpus runner. Each fixture is isolated with a hard timeout."""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import Error as BrowserError

from .export_docx import export_docx
from .export_pdf import export_pdf
from .extract_docx import extract_docx
from .extract_pdf import extract_pdf
from .generate_fixtures import FIXTURES, ROOT, generate
from .guards import Edit, apply_edit, protected, validate_protected
from .measure import compare, geometry_from_render
from .models import DocumentError, Limits
from .reconstruct import to_html
from .render_docx import render_docx

ARTIFACTS = ROOT / "artifacts"


def sample_edits(document):
    for section, operation, text in [
        ("skills", "add_skill", "Docker"),
        ("summary", "replace_summary", "Software engineer focused on reliable services."),
    ]:
        block = next(b for b in document.blocks if b.section == section and not b.heading)
        document = apply_edit(
            document,
            Edit(
                block.id,
                operation,
                text,
                document.revision,
                document.digest,
                approved=True,
                confirmed=True,
            ),
        )
    return document


def exercise(entry: dict, fixture_root: Path, output: Path, word: bool = True) -> dict:
    started = time.monotonic()
    source = fixture_root / entry["path"]
    directory = output / entry["id"]
    directory.mkdir(parents=True, exist_ok=True)
    extraction = (extract_pdf if source.suffix == ".pdf" else extract_docx)(source)
    result = {
        "id": entry["id"],
        "family": entry["family"],
        "extraction": extraction.status,
        "reasons": extraction.reasons,
        "source": str(source),
        "exports": {},
        "final_support": "unsupported",
        "errors": [],
    }
    if extraction.document:
        extraction.document.save(directory / "extracted.json")
        result["extraction_text_exact"] = (
            list(extraction.document.text) == entry["expected"]["expected_text"]
        )
        result["protected_text_exact"] = [t for _, t in protected(extraction.document)] == entry[
            "protected_text"
        ]
    if extraction.status != "supported":
        return result | {"seconds": round(time.monotonic() - started, 3)}
    original = extraction.require()
    reference = source
    if source.suffix == ".docx":
        reference = directory / "source-word.pdf"
        try:
            if not word:
                raise DocumentError("DOCX_RENDERER_DISABLED")
            result["source_renderer"] = render_docx(source, reference)
            original = geometry_from_render(original, reference)
        except (DocumentError, OSError, subprocess.TimeoutExpired) as exc:
            result["errors"].append(str(exc))
            result["final_support"] = "unverified"
            # Preserve native DOCX testing even if PDF geometry cannot be measured.
    original.save(directory / "original.json")
    working = sample_edits(original)
    working.save(directory / "working.json")
    validate_protected(original, working)
    result["working_protected_exact"] = protected(original) == protected(working)
    tolerance = 3 if entry["family"] == "single" else 4
    for version, document in [("baseline", original), ("modified", working)]:
        (directory / f"{version}.html").write_text(to_html(document), encoding="utf-8")
        for fmt, exporter in [("pdf", export_pdf), ("docx", export_docx)]:
            key = f"{version}_{fmt}"
            target = directory / f"{version}.{fmt}"
            try:
                evidence = exporter(document, target)
                result["exports"][key] = evidence
                rendered = target
                if fmt == "docx":
                    rendered = directory / f"{version}-word.pdf"
                    if not word:
                        raise DocumentError("DOCX_RENDERER_DISABLED")
                    evidence["renderer"] = render_docx(target, rendered)
                    # Text and page geometry are independently checked after Word renders.
                    from .export_pdf import validate_pdf

                    evidence["render_validation"] = validate_pdf(document, rendered)
                if version == "baseline" and reference.is_file() and reference.suffix == ".pdf":
                    evidence["fidelity"] = compare(
                        reference, rendered, directory / f"compare-{fmt}", tolerance
                    )
                if version == "modified":
                    # Exact expected text, including protected content, checked by validate_pdf.
                    evidence["protected_content_verified"] = True
            except (DocumentError, OSError, subprocess.TimeoutExpired, BrowserError) as exc:
                result["errors"].append(f"{key}: {type(exc).__name__}: {exc}")
                result["exports"].setdefault(key, {})["failure"] = str(exc)
    complete = all(
        f"{v}_{f}" in result["exports"] and "failure" not in result["exports"][f"{v}_{f}"]
        for v in ("baseline", "modified")
        for f in ("pdf", "docx")
    )
    fidelity = all(
        result["exports"].get(f"baseline_{f}", {}).get("fidelity", {}).get("passed", False)
        for f in ("pdf", "docx")
    )
    if complete and fidelity and result["extraction_text_exact"] and result["protected_text_exact"]:
        result["final_support"] = "automated_gates_passed_visual_review_pending"
    return result | {"seconds": round(time.monotonic() - started, 3)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", help="Internal isolated-worker fixture ID")
    parser.add_argument("--output", type=Path, default=ARTIFACTS / "corpus")
    parser.add_argument("--without-word", action="store_true")
    args = parser.parse_args()
    if args.fixture:
        entries = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
        entry = next(e for e in entries if e["id"] == args.fixture)
        result = exercise(entry, FIXTURES, args.output, not args.without_word)
        (args.output / entry["id"] / "result.json").write_text(
            json.dumps(result, indent=2), encoding="utf-8"
        )
        return
    entries = generate()
    args.output.mkdir(parents=True, exist_ok=True)
    results = []
    for entry in entries:
        command = [
            sys.executable,
            "-m",
            "experiments.document_feasibility.run",
            "--fixture",
            entry["id"],
            "--output",
            str(args.output.resolve()),
        ]
        if args.without_word:
            command.append("--without-word")
        try:
            process = subprocess.run(
                command,
                check=False,
                capture_output=True,
                text=True,
                timeout=Limits().timeout_seconds,
                cwd=ROOT.parents[1],
            )
            if process.returncode:
                raise DocumentError(process.stderr[-2000:])
            result = json.loads(
                (args.output / entry["id"] / "result.json").read_text(encoding="utf-8")
            )
        except (subprocess.TimeoutExpired, DocumentError) as exc:
            result = {
                "id": entry["id"],
                "family": entry["family"],
                "extraction": "worker_failure",
                "final_support": "unverified",
                "errors": [str(exc)],
            }
        results.append(result)
        (args.output / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"{entry['id']}: {result['final_support']}", flush=True)


if __name__ == "__main__":
    main()
