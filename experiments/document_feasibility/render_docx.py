"""Real Word rendering fallback for U00 on Windows, with bounded subprocess time."""

import json
import subprocess
from pathlib import Path

import pymupdf as fitz

from .models import DocumentError


def render_docx(source: Path, target: Path, timeout: int = 60) -> dict:
    target.parent.mkdir(parents=True, exist_ok=True)
    metadata = target.with_suffix(".renderer.json")
    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(Path(__file__).with_name("render_word.ps1")),
            "-InputDocument",
            str(source.resolve()),
            "-OutputPdf",
            str(target.resolve()),
            "-MetadataPath",
            str(metadata.resolve()),
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode or not target.is_file():
        raise DocumentError("DOCX_RENDER_FAILED: " + result.stderr.strip()[:800])
    evidence = json.loads(metadata.read_text(encoding="utf-8-sig"))
    with fitz.open(target) as pdf:
        for index, page in enumerate(pdf):
            page.get_pixmap(matrix=fitz.Matrix(2, 2)).save(
                target.parent / f"{target.stem}-page-{index + 1}.png"
            )
        evidence["pages"] = len(pdf)
    return evidence


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    print(json.dumps(render_docx(args.source, args.target), indent=2))
