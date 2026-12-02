# Resume Modifier

AI-powered resume tailoring and ATS analysis, developed sequentially from the supplied PRD.

Repository: [Rohan-1103/ResumeModifyer](https://github.com/Rohan-1103/ResumeModifyer). Setup and verification instructions are in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

Current stage: **U11 protected-content validation verified with 100% validator coverage and full native regressions.** Supported PDF fixtures retain U00 fidelity gates; DOCX flow remains review-only. Linux image verification retains U08's Docker datastore limitation; hosted CI remains unverified. U12 has not started.

The application has Next.js, FastAPI, PostgreSQL, secure sessions and private upload/replacement APIs. U05 adds shared document schemas and immutable baselines; U06/U07 add PDF/DOCX parsers. U08 adds bounded local Tesseract recovery only for pages needing OCR, with actual word confidence/coordinates and an explicit unverified-candidate boundary. Enabled scan uploads remain pending; no OCR text is automatically accepted as original content. U09 adds source-bound section annotations; U10 adds editable layout reconstruction and fidelity checks. U11 validates proposed footprints and completed candidates against immutable originals and server-owned mode. No label or guard receipt grants edit permission. Workflow/frontend integration and tailoring remain later units.

- [Protected-content guards and integration boundaries](docs/PROTECTION.md)
- [U11 specification](specs/units/U11-protected-content/spec.md)
- [U11 verification report](specs/units/U11-protected-content/test-report.md)
- [Layout reconstruction usage and supported boundaries](docs/RECONSTRUCTION.md)
- [U10 specification](specs/units/U10-layout-reconstruction/spec.md)
- [U10 verification report](specs/units/U10-layout-reconstruction/test-report.md)
- [Section identification usage and boundaries](docs/SECTIONS.md)
- [U09 specification](specs/units/U09-section-identification/spec.md)
- [U09 verification report](specs/units/U09-section-identification/test-report.md)

- [Run and verify the foundation](docs/DEVELOPMENT.md)
- [U01 specification](specs/units/U01-application-foundation/spec.md)
- [U01 verification report](specs/units/U01-application-foundation/test-report.md)
- [Persistence development and PostgreSQL tests](docs/PERSISTENCE.md)
- [U02 specification](specs/units/U02-database-persistence/spec.md)
- [U02 verification report](specs/units/U02-database-persistence/test-report.md)
- [Session API usage](docs/SESSIONS.md)
- [U03 specification](specs/units/U03-session-management/spec.md)
- [U03 verification report](specs/units/U03-session-management/test-report.md)
- [Upload API, storage and limits](docs/UPLOADS.md)
- [U04 specification](specs/units/U04-file-upload/spec.md)
- [U04 verification report](specs/units/U04-file-upload/test-report.md)
- [Production CDM contract and usage](docs/CDM.md)
- [U05 specification](specs/units/U05-canonical-document-model/spec.md)
- [U05 verification report](specs/units/U05-canonical-document-model/test-report.md)
- [PDF parser usage and boundaries](docs/PDF-PARSING.md)
- [U06 specification](specs/units/U06-pdf-parsing/spec.md)
- [U06 verification report](specs/units/U06-pdf-parsing/test-report.md)
- [Native DOCX parser usage and boundaries](docs/DOCX-PARSING.md)
- [U07 specification](specs/units/U07-docx-parsing/spec.md)
- [U07 verification report](specs/units/U07-docx-parsing/test-report.md)
- [OCR setup and review boundary](docs/OCR.md)
- [U08 specification](specs/units/U08-ocr-fallback/spec.md)
- [U08 verification report](specs/units/U08-ocr-fallback/test-report.md)

The experiment evaluated 20 synthetic fixtures: 14 passed both export formats and visual review; 6 were excluded. All 80 tests passed. Python statement coverage is 84.94%, with 100% for the edit/protection guards. These results establish a limited feasibility boundary, not arbitrary-document support.

- [Measured feasibility report](experiments/document_feasibility/feasibility_report.md)
- [Run the standalone experiment](experiments/document_feasibility/README.md)

- [Original requirements](docs/PRD.md)
- [Architecture specification](docs/ARCHITECTURE.md), extracted from Part B of the PRD
- [Project constitution](specs/constitution.md)
- [Agent development rules](AGENTS.md), extracted from section 39 of the PRD
- [U00 specification](specs/units/U00-document-feasibility/spec.md)
- [U00 implementation plan](specs/units/U00-document-feasibility/plan.md)
- [U00 acceptance gates](specs/units/U00-document-feasibility/acceptance.md)
- [U00 status report](specs/units/U00-document-feasibility/test-report.md)

U00, U01 and U02 were authorized on 2026-11-29. U03 through U09 were authorized separately and verified on 2026-11-30. U10 and U11 were authorized separately and verified on 2026-12-02. Later units must not begin automatically. Scans, graphic-heavy pages, merged tables and bordered-table PDF reconstruction remain outside U00's demonstrated reconstruction boundary. Parsing/OCR can retain additional content but does not establish export fidelity. The application does not invoke the experiment or expose the later workflow features.
