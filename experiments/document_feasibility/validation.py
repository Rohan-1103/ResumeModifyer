"""Export boundary: distrust CDMs presented directly to an exporter."""

from hashlib import sha256
from pathlib import Path

from .extract_docx import extract_docx
from .extract_pdf import extract_pdf
from .guards import validate_protected
from .models import CDM, DocumentError


def validate_source(document: CDM) -> None:
    source = Path(document.source)
    if sha256(source.read_bytes()).hexdigest() != document.source_hash:
        raise DocumentError("SOURCE_HASH_MISMATCH")
    baseline = (extract_pdf if document.source_format == "pdf" else extract_docx)(source).require()
    if tuple((b.id, b.section, b.heading, b.anchor) for b in baseline.blocks) != tuple(
        (b.id, b.section, b.heading, b.anchor) for b in document.blocks
    ):
        raise DocumentError("STRUCTURE_CHANGED")
    if any(a.text != b.text for a, b in zip(baseline.blocks, document.blocks) if a.heading):
        raise DocumentError("PROTECTED_HEADING")
    validate_protected(baseline, document)
