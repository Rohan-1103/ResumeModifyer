# U08 OCR contracts

`await app.parsing.service.parse_pdf_with_ocr(content, resume_id, private_temp_root, limits)` is an internal PDF producer. Authorize/read the immutable upload first. Use `OCRLimits.from_settings(settings)` to forward backend enablement, language, model path, raster/confidence and upload limits. No public parsing endpoint, job orchestration, user-confirmation flow or automatic baseline write is added. Existing parse_pdf/parse_docx contracts stay unchanged.

The existing disposable worker retains its 512 MiB memory cap and one-process Windows job limit. tesserocr invokes Tesseract's native API in that same process, with no CLI shell/child process, provider request or request-time model download. The parent enforces the overall timeout and output bound, strips secrets from the environment, checks result source UUID/SHA-256/format/revision and reaps the worker before deleting its private temporary directory. OpenMP thread count is limited to one. These are process/resource bounds, not an OS filesystem/network sandbox.

## Model/configuration

The only supported language is `eng`, backed by official tessdata_fast tag 4.1.0 data pinned in backend/ocr-models.json. SHA-256 is **7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2**, size **4,113,088 bytes**. Both bootstrap and runtime validate the hash. Missing/corrupt/unavailable data returns OCR_UNAVAILABLE; no fallback to another model/provider occurs. A new language needs a separately approved/tested model configuration, not an arbitrary upload-provided file or language string.

Run `uv run --frozen python scripts/fetch_ocr_models.py` from backend/ before development or tests. It downloads only this public data into ignored resources/tessdata, validates the checksum and never handles resume data. Docker runs the same bootstrap while building; CI provisions data before tests. Production requests stay offline. Native configuration uses OCR_TESSDATA_PATH; Compose uses its bundled /app/resources/tessdata path.

Defaults: OCR_ENABLED=true, OCR_LANGUAGE=eng, 200 DPI, 8,000,000 pixels per raster, maximum edge 4096, 15-second recognition timeout per page, 30-second overall process timeout, 5,000 OCR words, 100,000 characters, 1,000 output/attempted lines, 10 MiB input and 10 pages. Native selection threshold is 0.8 usable-character confidence. Raster DPI/edge/pixel caps are combined before allocation and checked afterward. U05's independent byte/node/depth CDM budgets remain in force. The TSV payload is capped at 8 MiB and the parent result at 12 MiB. Very large/complex documents can fail these limits instead of losing content silently.

## Selection and output

Reuse U06 native extraction, retaining a worker-internal partial model only while U08 assembles its result. The retain_scanned keyword is internal producer support; its default remains false, so legacy PDF scans still return OCR_REQUIRED without a document. OCR is selected only for pages with zero native characters or native decoding confidence below the threshold. Native pages retain their extracted content and are never passed to Tesseract. Malicious/encrypted/malformed/over-limit PDFs are rejected before recovery.

Only an entirely white rendered raster is classified as certainly empty. Faint marks, noise and off-white backgrounds go through OCR; nonblank pages with no recognized words are unreadable and require review/replacement. This conservative distinction prevents faint visible content being silently called blank.

Tesseract's API TSV has no header; the adapter adds the known header, validates rows, rejects malformed/nonfinite/negative/out-of-image values and keeps word text, block/paragraph/line/order and word confidence. Coordinates are converted from raster pixels to original unrotated crop-box points using the PDF derotation transform. Text lines use native OCR group identities and U06's conservative geometric reading-order helper. A single space is generated between OCR words; source spacing, typography, table structure and exact reading order are not inferred as verified facts. All words, including low-confidence words, remain visible in the review candidate rather than being silently filtered.

Word confidence is the actual Tesseract score divided by 100. Page confidence is a recognized-character-weighted word average. A page is low_confidence if its mean is below 0.85 or any word below 0.6 (configurable). Candidate document confidence is the minimum component page confidence. These are heuristic OCR/decoding scores, not calibrated probabilities or proof of factual correctness.

Scanned orientation is explicitly unverified. PDF metadata rotation produces ROTATION_REVIEW_REQUIRED; all nonblank recovered pages produce ORIENTATION_UNVERIFIED, including rotated pixels without metadata. U08 flags rather than automatically correcting orientation. OSD, deskewing, handwriting, arbitrary languages and exact raster-layout reconstruction are not implemented.

## Review boundary

OCRResult is frozen, with status, document, candidate, reasons and per-page reports:

- `parsed`: native-only content, with `document` and native page statuses. OCR disabled does not prevent native-only PDFs being parsed.
- `needs_review`: `candidate` contains unverified recovered/native content and `document` is **always null**, even for high-confidence recognition. Known low confidence additionally carries LOW_OCR_CONFIDENCE. No low-confidence original is exposed.
- `empty`: all pages are certainly empty; no document/candidate.
- `unsupported`: OCR_DISABLED or OCR_UNAVAILABLE; no partial baseline. Enable/install OCR or replace with an editable text PDF/DOCX.
- `rejected`: limits or OCR_TIMEOUT/PROCESSING_TIMEOUT; preserve source and retry with a clearer/smaller replacement or appropriate operational configuration.
- `invalid`: malformed source/invalid OCR output, using fixed sanitized codes.

Per-page status is native, ocr, low_confidence, empty or unreadable, with actual words/confidence and raster dimensions where rendered. Page/source bindings and the candidate/original split are validated together. Candidate uses CDM 1.0 with unknown/protected sections, source boxes/evidence, unknown OCR fonts and explicit layout/review warnings. OCR replaces only selected page content in a new candidate; original bytes and native model values are unchanged. Source assets/evidence can remain as immutable provenance even when their blocks are replaced in the candidate.

The result's candidate is **not an approved original baseline**. Never feed it into U05's initializer merely because it is schema-valid or has a high score. Future human review/correction/reconstruction services must provide their own server-validated confirmation boundary. U08 has no OCR candidate initialization path; using result.document for a recovered scan fails OriginalDocument validation because it is null. Source evidence here identifies the raster location, not proof that a recognized claim is true.

## Upload and cleanup

When OCR is enabled, structurally safe scans can be uploaded as pending with OCR_REQUIRED and LAYOUT_REVIEW_REQUIRED; verified PDF page count remains known. No original/working CDM or protected hash is written. Disabled OCR keeps the explicit unsupported upload error and advises enabling OCR or replacing with text PDF/DOCX. Missing language data does not destroy an admitted original; later processing returns OCR_UNAVAILABLE. Native-only upload behavior is unchanged.

Selected rasters live only in a random directory inside the parent's private parsing directory. Individual images are removed after recognition; directory cleanup also runs on native error, low confidence and timeout. Parent termination/cancellation removes remaining nested images after reaping the worker. No image, recognized text, model path, URL or native error is logged. Tests use synthetic data only.

References: [Tesserocr API and confidence output](https://github.com/sirfz/tesserocr), [Tesseract usage/orientation](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html), [pinned English data](https://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0).
