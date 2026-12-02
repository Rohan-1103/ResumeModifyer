# U08 evidence

Final local execution: 2026-11-30 (Asia/Calcutta). Backend XML/coverage record 505 passed, zero failed/skipped, 124.08 seconds. Frontend: 23 passed in 6.35 seconds. U00 native fidelity: 80 passed in 110.43 seconds. These are 608 unique pytest/Vitest cases; no Docker smoke is counted as passing.

backend-tests.xml/backend-coverage.json, frontend-tests.xml/frontend-coverage.json, u00-regression.xml, postgres.json, ocr-runtime.json and container.json retain actual final evidence. XML contains framework-generated paths/timestamps and synthetic test names. No database credentials, connection URL, uploaded resume content or model binary is retained here. Models/scratch inputs remain ignored and are independently checksum-validated.

Container evidence records an environment block: Docker 29.9.3 and valid Compose configuration, followed by libnetwork state-store I/O failure and containerd read-only metadata failure on retry. No backend image or Linux OCR smoke succeeded. Native Windows memory-capped Tesseract workers passed; no hosted CI result is claimed.
