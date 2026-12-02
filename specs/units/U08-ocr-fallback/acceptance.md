# U08 acceptance

- U08-T01–T08 pass: clear/low-confidence/rotated/blank/mixed scans, timeout, disabled OCR and temporary-image cleanup.
- Actual Tesseract recognizes synthetic scan text with genuine word confidence/geometry; only required pages receive OCR.
- No recovered OCR is exposed as a verified original document; low-confidence text requires review/replacement.
- Native bytes/content and source identity remain intact; schema-valid candidates are explicitly unverified.
- File/page/raster/word/text/time/output/memory guards, safe source inspection, model checks and cleanup pass.
- Scan admission stays owned/pending and cannot automatically create original/working snapshots.
- All mandatory backend/PostgreSQL/security, frontend and U00 fidelity tests pass without skips; backend >=80%, OCR core >=90% coverage. Document optional environment/container blockers honestly.
- Update actual evidence/test-report and stop before U09.
