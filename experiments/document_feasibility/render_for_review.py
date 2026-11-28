"""Rasterize corpus candidates using an explicitly selected Poppler executable."""

import argparse
import json
import subprocess
from pathlib import Path

from .run import ARTIFACTS


def render(poppler: Path) -> list[dict]:
    root = ARTIFACTS / "corpus"
    results = json.loads((root / "results.json").read_text(encoding="utf-8"))
    inventory = []
    for result in results:
        if result["extraction"] != "supported":
            continue
        directory = root / result["id"]
        source = (
            directory / "source-word.pdf"
            if result["source"].endswith(".docx")
            else Path(result["source"])
        )
        paths = [("source", source)] + [
            (name, directory / f"{name}.pdf")
            for name in ("baseline", "baseline-word", "modified", "modified-word")
        ]
        for name, pdf in paths:
            if not pdf.is_file():
                continue
            destination = directory / "review"
            destination.mkdir(exist_ok=True)
            prefix = destination / name
            subprocess.run(
                [str(poppler), "-r", "144", "-png", str(pdf), str(prefix)],
                check=True,
                capture_output=True,
                timeout=60,
            )
            pages = sorted(str(p.resolve()) for p in destination.glob(f"{name}-[0-9]*.png"))
            inventory.append(
                {
                    "fixture": result["id"],
                    "version": name,
                    "source_pdf": str(pdf),
                    "pages": pages,
                    "review": "pending",
                }
            )
    (root / "review-index.json").write_text(json.dumps(inventory, indent=2), encoding="utf-8")
    return inventory


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdftoppm", type=Path, required=True)
    args = parser.parse_args()
    inventory = render(args.pdftoppm)
    print(f"Rendered {sum(len(i['pages']) for i in inventory)} pages from {len(inventory)} PDFs")
