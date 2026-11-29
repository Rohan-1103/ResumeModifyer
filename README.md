# Resume Modifier

AI-powered resume tailoring and ATS analysis, developed sequentially from the supplied PRD.

Current stage: **U04 private upload and replacement verified against PostgreSQL, disk and native HTTP.** Docker/Compose runtime and hosted CI verification remain pending. U05 has not started.

The application has a Next.js/TypeScript frontend, FastAPI, PostgreSQL, secure sessions and private PDF/DOCX upload/replacement APIs. Uploads remain pending parsing with explicit layout/pagination warnings. CDM parsing, frontend workspace integration and tailoring remain assigned to later units.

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

U00, U01 and U02 were authorized on 2026-11-29. U03 and U04 were authorized separately and verified on 2026-11-30. Later units must not begin automatically. Scans, graphic-heavy pages, merged tables and bordered-table PDF reconstruction remain outside U00's demonstrated document support boundary. The U01 application does not invoke the experiment or claim these document features are available.
