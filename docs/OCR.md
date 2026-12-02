# OCR fallback

U08 adds local Tesseract fallback for scanned PDFs. From backend/:

```powershell
uv sync --frozen
uv run --frozen python scripts/fetch_ocr_models.py
$env:TEST_OCR_TESSDATA_PATH = (Resolve-Path resources/tessdata).Path
```

The explicit bootstrap fetches checksum-pinned public English model data. It is not run during a resume request. tesserocr wheels bundle the engine/runtime dependencies; no system Tesseract installer is needed on the verified host. Missing/corrupt data produces OCR_UNAVAILABLE, with no external provider fallback.

After authorizing and reading an immutable upload, call `await parse_pdf_with_ocr(content, resume_id, private_temp_root, OCRLimits.from_settings(settings))` from app.parsing.service / app.parsing.ocr_contracts. OCR_ENABLED=false rejects only inputs that need fallback; native PDFs continue to work. Native page selection, DPI/pixel/edge limits, per-page Tesseract timeout and the existing memory-capped worker keep processing bounded. Existing parse_pdf behavior remains available for native-only producers.

Review `status`, `reasons` and `pages`. Recovered text is **always in candidate**, with **document=null**, even for high confidence. Low confidence, unreadable/faint marks, unknown orientation and unsupported layout require review/replacement. Scores are Tesseract heuristics rather than proof of correct names, experience or metrics. Never initialize a baseline from candidate before a future server-validated human confirmation flow. Native-only results may use document through U05's existing initializer.

Enabled safe scan uploads are pending and report OCR_REQUIRED. They do not automatically run recovery or populate an original/working model. Original bytes stay immutable. No public OCR endpoint, confirmation UI, semantic section classification, reconstruction or export is added here.

English printed scans are the current supported language/input subset. Rotation is flagged, not automatically corrected; OCR fonts and exact design/spacing remain unknown. Only entirely white rasters are called empty; faint marks remain reviewable. Temporary images are private and removed after processing/failure/cancellation. See the [full contract](../specs/units/U08-ocr-fallback/contracts.md) and [test report](../specs/units/U08-ocr-fallback/test-report.md).

Run the complete backend suite with both a disposable TEST_DATABASE_URL ending `_test` and TEST_OCR_TESSDATA_PATH set. CI installs model data before tests; the backend Dockerfile provisions the same pinned data at build time. Compose forwards OCR enablement/limits and uses the bundled /app/resources/tessdata. No model or server configuration is forwarded to the frontend.
