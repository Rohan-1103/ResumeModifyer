# U10 evidence

Final native verification snapshots, 2026-12-02 (Asia/Calcutta):

- `backend-tests.xml`: 603 passing cases, no failures/errors/skips.
- `frontend-tests.xml`: 23 passing cases, no failures/errors/skips.
- `u00-regression.xml`: 80 passing document fidelity cases, no failures/errors/skips.
- `backend-coverage.json`, `frontend-coverage.json`: actual measured coverage from those final runs.
- `summary.json`: counts parsed from final JUnit and application/reconstruction totals derived from coverage JSON.
- `fixture-fidelity.json`: independent source/output comparisons for all 11 U00 PDF fixtures, 13 pages.
- `visual-1.png` through `visual-5.png`: reviewed original/reconstructed contact sheets from the final backend integration run. Original source fixtures remain under experiments/document_feasibility/fixtures. Raw 144-DPI page rasters and internal rendered PDFs remain in ignored U10 artifacts/backend-final/ test directories.
- `visual-review.json`: actual review decision, support boundary and SHA-256 hashes for those contact sheets.
- `postgres.json`: sanitized real version, dedicated disposable database, restricted-role flags and migration head.
- `checks.json`: actual lint/type/dependency/build/canary/Compose configuration results, renderer version and cluster shutdown.

No production resumes, personal data, passwords, provider keys or browser binaries are retained here. Fixtures contain only authored synthetic data. Duplicate pytest `current` links are excluded from counts and visual evidence. Browser comparisons demonstrate only these layouts on the recorded host; they are not hosted CI, Linux runtime, unrestricted PDF support, Word-equivalent DOCX flow, factual approval or edit authorization. See test-report.md for commands, corrections and limitations.
