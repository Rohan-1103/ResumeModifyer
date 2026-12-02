"""Single-use bounded structural inspector. Never print document text or native errors."""

import json
import posixpath
import re
import stat
import sys
from io import BytesIO
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import unquote
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from app.uploads.limits import bound_memory

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT = "http://schemas.openxmlformats.org/package/2006/content-types"
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"


def pdf(path: Path, limits: dict[str, int]) -> dict[str, Any]:
    import pymupdf

    pymupdf.TOOLS.mupdf_display_errors(False)  # type: ignore[no-untyped-call]
    pymupdf.TOOLS.mupdf_display_warnings(False)  # type: ignore[no-untyped-call]
    raw = path.read_bytes()
    if not raw.startswith(b"%PDF-") or not raw.rstrip().endswith(b"%%EOF"):
        raise ValueError
    with pymupdf.open(path) as document:  # type: ignore[no-untyped-call]
        if document.needs_pass or document.is_encrypted or document.metadata.get("encryption"):
            return {"error": "ENCRYPTED"}
        if document.is_repaired or not 1 <= document.page_count <= limits["pages"]:
            return {"error": "INVALID_PAGES_OR_STRUCTURE"}
        if document.embfile_count() or document.is_form_pdf:
            return {"error": "ACTIVE_CONTENT"}
        for xref in range(1, document.xref_length()):
            if re.search(
                r"/(JavaScript|JS|Launch|GoToR|GoToE|SubmitForm|ImportData|"
                r"OpenAction|AA|RichMediaContent|EmbeddedFiles)\b",
                document.xref_object(xref, compressed=False),
            ):
                return {"error": "ACTIVE_CONTENT"}
            for key in ["JS", "AA", "OpenAction", "EF", "RichMediaContent"]:
                if document.xref_get_key(xref, key)[0] != "null":
                    return {"error": "ACTIVE_CONTENT"}
            if document.xref_get_key(xref, "S")[1] in {
                "/JavaScript",
                "/Launch",
                "/SubmitForm",
                "/ImportData",
            }:
                return {"error": "ACTIVE_CONTENT"}
        if any(not page.get_text().strip() for page in document):
            return {"error": "SCANNED_PDF", "pages": document.page_count}
        return {
            "pages": document.page_count,
            "declared_pages": None,
            "warnings": ["LAYOUT_REVIEW_REQUIRED"],
        }


def docx(path: Path, limits: dict[str, int]) -> dict[str, Any]:
    return inspect_docx_bytes(path.read_bytes(), limits)


def inspect_docx_bytes(raw_content: bytes, limits: dict[str, int]) -> dict[str, Any]:
    from defusedxml import ElementTree

    if not raw_content.startswith(b"PK\x03\x04"):
        raise ValueError
    with ZipFile(BytesIO(raw_content)) as archive:
        entries = archive.infolist()
        if not 1 <= len(entries) <= limits["entries"]:
            return {"error": "ARCHIVE_LIMIT"}
        names: set[str] = set()
        parts: dict[str, Any] = {}
        total = 0
        for entry in entries:
            name = entry.filename
            parsed = PurePosixPath(name)
            if (
                name.casefold() in names
                or name.rstrip("/") != parsed.as_posix()
                or "\\" in entry.orig_filename
                or "\x00" in entry.orig_filename
                or "\\" in name
                or parsed.is_absolute()
                or ".." in parsed.parts
                or ":" in name
                or stat.S_ISLNK(entry.external_attr >> 16)
                or entry.flag_bits & 1
                or entry.compress_type not in {ZIP_STORED, ZIP_DEFLATED}
            ):
                return {"error": "UNSAFE_ARCHIVE"}
            names.add(name.casefold())
            if any(
                part in name.lower() for part in ["vbaproject", "activex/", "embeddings/"]
            ) or name.lower().endswith((".exe", ".dll", ".bin", ".zip")):
                return {"error": "ACTIVE_CONTENT"}
            total += entry.file_size
            if (
                total > limits["expanded"]
                or entry.file_size > 10 * 1024 * 1024
                or entry.file_size > max(1, entry.compress_size) * limits["ratio"]
            ):
                return {"error": "ARCHIVE_LIMIT"}
            if entry.is_dir():
                continue
            # Bounded reads verify actual expansion and CRC, even for non-XML members.
            with archive.open(entry) as source:
                raw = source.read(min(entry.file_size, 10 * 1024 * 1024) + 1)
                if len(raw) != entry.file_size:
                    raise ValueError
            if name.endswith((".xml", ".rels")):
                parts[name] = ElementTree.fromstring(raw, forbid_dtd=True)
        if not {"[Content_Types].xml", "_rels/.rels", "word/document.xml"} <= parts.keys():
            raise ValueError
        content = parts["[Content_Types].xml"]
        if content.tag != f"{{{CONTENT}}}Types" or not any(
            item.get("PartName") == "/word/document.xml" and item.get("ContentType") == DOCX_TYPE
            for item in content
        ):
            raise ValueError
        defaults = {
            item.get("Extension"): item.get("ContentType")
            for item in content
            if item.tag == f"{{{CONTENT}}}Default"
        }
        overrides = {
            item.get("PartName"): item.get("ContentType")
            for item in content
            if item.tag == f"{{{CONTENT}}}Override"
        }
        for entry in entries:
            if entry.is_dir() or entry.filename == "[Content_Types].xml":
                continue
            content_type = overrides.get("/" + entry.filename) or defaults.get(
                entry.filename.rsplit(".", 1)[-1]
            )
            if not content_type:
                raise ValueError
            if any(
                word in content_type.lower()
                for word in ["macroenabled", "vbaproject", "oleobject", "activex"]
            ):
                return {"error": "ACTIVE_CONTENT"}
        if parts["word/document.xml"].tag != f"{{{W}}}document":
            raise ValueError
        if parts["word/document.xml"].find(f"{{{W}}}body") is None:
            raise ValueError
        for element in parts["word/document.xml"].iter():
            if element.tag in {f"{{{W}}}altChunk", f"{{{W}}}object"}:
                return {"error": "ACTIVE_CONTENT"}
            if element.tag in {f"{{{W}}}instrText", f"{{{W}}}fldSimple"}:
                field = (element.text or element.get(f"{{{W}}}instr", "")).strip().upper()
                if field.split(" ", 1)[0] in {"DDE", "DDEAUTO", "INCLUDETEXT", "INCLUDEPICTURE"}:
                    return {"error": "ACTIVE_CONTENT"}
        for name, root in parts.items():
            if name.endswith(".rels"):
                if root.tag != f"{{{REL}}}Relationships":
                    raise ValueError
                for link in root:
                    if link.get("Type", "").rsplit("/", 1)[-1] in {
                        "oleObject",
                        "package",
                        "control",
                        "attachedTemplate",
                        "aFChunk",
                    }:
                        return {"error": "ACTIVE_CONTENT"}
                    if link.get("TargetMode") != "External":
                        target = unquote(link.get("Target", ""), errors="strict")
                        if "\\" in target or ":" in target:
                            return {"error": "UNSAFE_ARCHIVE"}
                        resolved = posixpath.normpath(
                            target.lstrip("/")
                            if target.startswith("/")
                            else str(PurePosixPath(name).parent.parent / target)
                        )
                        if resolved.startswith("../") or resolved not in archive.namelist():
                            return {"error": "UNSAFE_ARCHIVE"}
                    if link.get("TargetMode") == "External" and not (
                        link.get("Type", "").endswith("/hyperlink")
                        and link.get("Target", "").startswith(("https://", "http://", "mailto:"))
                    ):
                        return {"error": "EXTERNAL_RESOURCE"}
        if not any(
            link.get("Type", "").endswith("/officeDocument")
            and link.get("Target") in {"word/document.xml", "/word/document.xml"}
            for link in parts["_rels/.rels"]
        ):
            raise ValueError
        declared = None
        if "docProps/app.xml" in parts:
            value = parts["docProps/app.xml"].find(
                "{http://schemas.openxmlformats.org/officeDocument/2006/extended-properties}Pages"
            )
            if value is not None and value.text:
                declared = int(value.text)
                if not 1 <= declared <= limits["pages"]:
                    return {"error": "INVALID_PAGES_OR_STRUCTURE"}
        manual = 1 + sum(
            br.get(f"{{{W}}}type") == "page" for br in parts["word/document.xml"].iter(f"{{{W}}}br")
        )
        if manual > limits["pages"]:
            return {"error": "INVALID_PAGES_OR_STRUCTURE"}
        return {
            "pages": None,
            "declared_pages": declared,
            "warnings": ["LAYOUT_REVIEW_REQUIRED", "DOCX_PAGE_COUNT_UNVERIFIED"],
        }


def main() -> None:
    try:
        bound_memory()
    except Exception:
        print(json.dumps({"error": "RESOURCE_LIMIT_UNAVAILABLE"}))
        return
    try:
        path, kind, limits = Path(sys.argv[1]), sys.argv[2], json.loads(sys.argv[3])
        result = pdf(path, limits) if kind == "pdf" else docx(path, limits)
    except Exception:
        result = {"error": "CORRUPT_DOCUMENT"}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
