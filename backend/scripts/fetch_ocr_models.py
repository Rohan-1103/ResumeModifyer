"""Explicit build/developer bootstrap. No uploaded data or request-time download."""

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

MODEL = json.loads((Path(__file__).resolve().parents[1] / "ocr-models.json").read_text())["eng"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--destination", type=Path, default=Path("resources/tessdata"))
    destination = parser.parse_args().destination
    with urllib.request.urlopen(MODEL["url"], timeout=30) as response:
        content = response.read(5 * 1024 * 1024)
    if hashlib.sha256(content).hexdigest() != MODEL["sha256"]:
        raise SystemExit("OCR model checksum mismatch")
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "eng.traineddata").write_bytes(content)
    print("Verified and installed English OCR data")


if __name__ == "__main__":
    main()
