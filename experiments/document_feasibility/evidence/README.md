# Measured U00 evidence

Captured 2026-11-29 from actual execution:

- `tests.xml`: 80 passing tests, zero failures/errors/skips.
- `coverage.json`, `coverage.xml`: 756 of 890 Python statements covered (84.9438202247191%); tests excluded. `guards.py` and `validation.py` are each 100% covered.
- `results.json`: all 20 fixture outcomes, both format comparisons, renderer versions, source/working hashes, artifact paths and validation history.
- `review-index.json`: 75 rendered PDFs / 95 individually inspected page images, with SHA-256 hashes and visual decisions.

Paths in this snapshot identify artifacts in the measured local workspace. Large generated exports and images are ignored by Git and can be regenerated with the documented commands. Review decisions apply to the recorded hashes, not to future regenerated images. Historical validation errors are retained for audit; final `errors`, `reinspection`, fidelity results and visual decisions determine the final outcome.

These are experiment results. They do not establish production security, deployment readiness, arbitrary PDF/DOCX support, or results on real candidate resumes.
