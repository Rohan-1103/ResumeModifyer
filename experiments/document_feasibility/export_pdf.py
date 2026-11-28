"""Real offline Chromium export with DOM overflow and reopened-content validation."""

import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf as fitz
from playwright.sync_api import sync_playwright

from .extract_pdf import extract_pdf
from .models import CDM, DEFAULT_LIMITS, DocumentError, Limits
from .reconstruct import to_html
from .validation import validate_source


def chromium_executable() -> str | None:
    configured = os.environ.get("U00_CHROMIUM_EXECUTABLE")
    if configured:
        return configured
    for candidate in [
        "C:/Program Files/Google/Chrome/Application/chrome.exe",
        "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    ]:
        if Path(candidate).is_file():
            return candidate
    return None


def normalized(texts) -> str:
    """Only line wrapping/whitespace transport normalization; words remain exact."""
    return " ".join(re.sub(r"(?:[ \t]*[\r\n]+[ \t]*)+", " ", text.strip()) for text in texts)


def validate_pdf(document: CDM, path: Path) -> dict:
    parsed = extract_pdf(path)
    if parsed.document is None:
        raise DocumentError("EXPORT_INVALID_PDF")
    actual = parsed.document
    # Validate the emitted PDF's actual content-stream order. Re-inferring columns
    # here would misread a small table as whole-page columns.
    with fitz.open(path) as pdf:
        emitted_text = tuple(p.get_text(sort=False) for p in pdf)
    if normalized(emitted_text) != normalized(document.text):
        raise DocumentError("EXPORT_TEXT_MISMATCH")
    if len(actual.pages) != len(document.pages):
        raise DocumentError("EXPORT_PAGE_COUNT_CHANGED")
    for page, expected in zip(actual.pages, document.pages):
        if abs(page.width - expected.width) > 1 or abs(page.height - expected.height) > 1:
            raise DocumentError("EXPORT_PAGE_SIZE_CHANGED")
    with fitz.open(path) as pdf:
        if any(not p.get_text().strip() for p in pdf):
            raise DocumentError("EXPORT_EMPTY_PAGE")
        for page in pdf:
            words = page.get_text("words")
            for word in words:
                if not (page.rect + (-0.5, -0.5, 0.5, 0.5)).contains(fitz.Rect(word[:4])):
                    raise DocumentError("EXPORT_CLIPPED_TEXT")
            for index, a in enumerate(words):
                for b in words[index + 1 :]:
                    overlap = fitz.Rect(a[:4]) & fitz.Rect(b[:4])
                    if overlap.width > 1 and overlap.height > 1:
                        raise DocumentError("EXPORT_OVERLAPPING_TEXT")
    return {
        "text_valid": True,
        "page_count": len(actual.pages),
        "revision": document.revision,
        "working_hash": document.digest,
        "network_requests_allowed": 0,
    }


def export_pdf(document: CDM, path: Path, limits: Limits = DEFAULT_LIMITS) -> dict:
    if path.resolve() == Path(document.source).resolve():
        raise DocumentError("IMMUTABLE_SOURCE")
    validate_source(document)
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent, prefix="u00-pdf-") as temp:
        pending = Path(temp) / "pending.pdf"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=True,
                executable_path=chromium_executable(),
                timeout=limits.timeout_seconds * 1000,
            )
            try:
                context = browser.new_context(java_script_enabled=False, service_workers="block")
                context.route("**/*", lambda route: route.abort())
                page = context.new_page()
                page.set_default_timeout(limits.timeout_seconds * 1000)
                page.set_content(to_html(document), wait_until="load")
                problems = page.evaluate("""() => {
                    const issues = [];
                    for (const section of document.querySelectorAll('.page')) {
                        const bounds = section.getBoundingClientRect();
                        const rects = [...section.querySelectorAll('.block')].map(b => {
                            const range = document.createRange(); range.selectNodeContents(b);
                            return {id:b.dataset.id, rect:range.getBoundingClientRect()};
                        });
                        for (const {id, rect:r} of rects) {
                            if (r.left < bounds.left-1 || r.right > bounds.right+1 ||
                                r.top < bounds.top-1 || r.bottom > bounds.bottom+1)
                                issues.push('CLIPPED:'+id);
                        }
                        for (let i=0;i<rects.length;i++) for(let j=i+1;j<rects.length;j++) {
                            const a=rects[i].rect, b=rects[j].rect;
                            if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1 &&
                               Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1)
                                issues.push('OVERLAP:'+rects[i].id+':'+rects[j].id);
                        }
                    } return issues;
                }""")
                if problems:
                    raise DocumentError("EXPORT_OVERFLOW: " + ", ".join(problems))
                first = document.pages[0]
                if any((p.width, p.height) != (first.width, first.height) for p in document.pages):
                    raise DocumentError("UNSUPPORTED_MIXED_PAGE_SIZES")
                page.pdf(
                    path=str(pending),
                    width=f"{first.width / 72}in",
                    height=f"{first.height / 72}in",
                    print_background=True,
                    margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
                )
            finally:
                browser.close()
        evidence = validate_pdf(document, pending)
        pending.replace(path)
    return {**evidence, "path": str(path.resolve()), "clipping_findings": []}
