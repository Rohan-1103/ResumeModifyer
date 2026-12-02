# Resume uploads and private storage

U04 implements backend upload/replacement and immutable original retrieval. It does not parse the Canonical Document Model, reconstruct layouts, edit resumes or add upload UI. A successful upload is structurally validated and **pending parsing**. It does not establish arbitrary-document fidelity; retain the [U00 support boundary](../experiments/document_feasibility/feasibility_report.md).

Create a [cookie session](SESSIONS.md) first. All requests use its server-resolved owner; no client session ID or storage key selects a file.

| Request | Contract |
| --- | --- |
| `POST /api/v1/resumes/upload` | Raw file bytes; creates the first resume, returns 201. Existing active resume produces 409. |
| `PUT /api/v1/resumes/current` | Raw replacement bytes; requires `X-Expected-Resume-ID` matching the current resume. Active tailoring workflow additionally requires `X-Confirm-Replacement: true`. Returns 200. |
| `GET /api/v1/resumes/current` | Explicit upload metadata, warnings, revision and parse status; no private path/CDM. |
| `GET /api/v1/resumes/current/original` | Exact original bytes as an attachment, no-store/nosniff; verifies the saved SHA-256 digest. |

Writes require the existing `X-Resume-Client: web` marker. Set `X-Resume-Filename` to `encodeURIComponent(file.name)` and Content-Type to `application/pdf` or `application/vnd.openxmlformats-officedocument.wordprocessingml.document`. A browser File with no reliable MIME may use `application/octet-stream`; actual signatures and structure are still validated. The filename is a sanitized display basename only. Multipart form data and Content-Encoding are unsupported; send File directly as the request body, avoiding form buffering/dependencies.

```javascript
const result = await fetch('http://localhost:8000/api/v1/resumes/upload', {
  method: 'POST', credentials: 'include', body: file,
  headers: {
    'X-Resume-Client': 'web',
    'X-Resume-Filename': encodeURIComponent(file.name),
    'Content-Type': file.type || 'application/octet-stream'
  }
});
```

To replace, use PUT/current with the current ID and explicit confirmation when requested. A missing/stale ID returns `REVISION_CONFLICT`; missing workflow confirmation returns `REPLACEMENT_CONFIRMATION_REQUIRED`. Do not blindly retry with a newly fetched ID: the user must confirm the currently visible context. Successful replacement removes previous resumes and cascades workflow analysis, confirmations, proposals, jobs and export records. Original/export bytes are deleted after commit via a durable queue. The session retains the selected JD reference and JD records, while the new resume remains pending parsing.

Validation errors use fixed actionable messages: 400 invalid headers/length; 413 file too large; 415 unsupported format/features; 422 corrupt/empty/encrypted/unsafe or over-page document; 504 upload/inspection timeout; 503 private storage/secure inspector unavailable. A failed validation or storage/database operation preserves the current workspace and original bytes. The normal API envelope/request UUID is retained. Downloads never expose a storage key or arbitrary local file path.

Default server-only settings (see root `.env.example`):

| Setting | Default |
| --- | ---: |
| TEMP_STORAGE_PATH | `./storage/temp` relative to backend process cwd |
| MAX_RESUME_FILE_SIZE_MB | 10 (MiB) |
| MAX_RESUME_PAGES | 10 |
| MAX_DOCX_EXPANDED_SIZE_MB | 50 (MiB) |
| MAX_DOCX_ENTRIES | 1000 |
| MAX_DOCX_COMPRESSION_RATIO | 100 |
| DOCUMENT_INSPECTION_TIMEOUT_SECONDS | 10 |
| RESUME_UPLOAD_TIMEOUT_SECONDS | 30 |

The provider streams to exclusive files under opaque session UUID/file UUID keys, bounds actual bytes independently of Content-Length, hashes the stream, and cleans partial writes. The storage directory is never a static/public mount. Use a dedicated private directory and appropriate deployment ACLs; new POSIX directories/files use 0700/0600. Symlink/junction/key escapes are rejected. The abstraction also permits a future non-local provider; the inspector uses a private bounded temporary snapshot rather than requiring a provider filesystem path.

PDFs are inspected with [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/document.html). Headers/trailer, corruption/repair, encryption, page count, text presence and dangerous actions/embedded content are checked. U08 permits safe image-only/scanned/blank-page PDFs as pending uploads with OCR_REQUIRED when OCR_ENABLED=true; disabled OCR returns an actionable unsupported error. This does not run OCR or verify recovered text. [OCR results](OCR.md) require a separate review boundary. Active features still cause conservative rejection; upload a clean PDF or DOCX.

DOCX inspection uses ZIP expansion/ratio/entry limits, bounded CRC-checked reads, canonical archive names, symlink/encryption/duplicate rejection, OPC content types/relationships and [defusedxml](https://github.com/tiran/defusedxml). It rejects macros, embedded active objects, DDE/external content fields, hostile external resources, DTD/entity XML and missing structural parts. Ordinary HTTP(S)/mailto hyperlinks remain inert and are never fetched. Archives are never extracted. These checks address [ZIP decompression pitfalls](https://docs.python.org/3.12/library/zipfile.html#decompression-pitfalls), not every possible viewer vulnerability or malware family.

Each inspection runs in a disposable process: 512 MiB memory cap (Windows Job Object or POSIX address-space limit), bounded stdout, no inherited database/provider credentials, no native parser logs, and a deadline that kills overdue workers. This is a resource/process boundary, not a complete OS security sandbox. Keep dependencies patched. Native Windows development must run Uvicorn **without `--reload`/multiple workers**: its normal Proactor loop supports subprocess inspection, while its reload subprocess configuration selects a loop without that support. The documented standard command uses this supported mode.

Every admitted document returns `LAYOUT_REVIEW_REQUIRED`. DOCX returns `DOCX_PAGE_COUNT_UNVERIFIED` and pages=null: supplied app metadata/manual page breaks can reject obvious over-limit files, but cannot establish actual pagination. Accurate DOCX page enforcement and editable-layout compatibility require later rendering/reconstruction. No empty/fabricated CDM or protected hash is stored. Migration 0002 permits all three fields to be null until one complete initialization, then preserves the original/hash/source/upload metadata. Working-document updates on pending resumes fail. Do not bypass this initialization guard to implement later parsing.

Run `uv run --frozen alembic upgrade head` before startup. Migration 0002 adds upload metadata, pending parse state, the session's retained JD reference with backend ownership guard, and `pending_file_deletions`. Downgrading refuses pending uploads rather than inventing an original CDM; remove such uploads through a planned authorized reset before rollback. Full rollback drops data and must use a disposable database or an explicitly planned destructive migration.

Database and filesystem commits cannot be one atomic operation. The new private file is written/validated first; database rollback compensates its deletion. Old original/export keys are enqueued in the same database transaction that removes their records, then drained after commit. Delete failures retain durable intent. Failed compensation deletion also queues its key when the database is available. Reset now enqueues existing originals/exports before cascading session data. Future lifecycle deletion must reuse enqueue_session_files before SessionRepository.delete; SQL cascades alone cannot remove filesystem content. The response's `previous_file_cleanup_scheduled` is scheduling status, not a false guarantee that a failing filesystem has already removed every byte.

For an explicit retry, from `backend/` with the correct private environment:

```powershell
uv run --frozen python -m app.uploads.cleanup
```

Each invocation attempts up to 100 queued keys and retains failures; repair storage and rerun as needed. There is no new periodic job. A process crash before database commit, simultaneous database/filesystem outage, or failed deletion of a partially written file can leave an unreachable candidate/scratch file. Such files are private and cannot be downloaded without an owning active database row; age-based orphan reconciliation/expiry scheduling belongs to U31. Do not claim cross-system crash atomicity or completed physical cleanup during an outage.

Compose stores files in the private `resume_files` named volume at `/app/storage`; the backend image creates writable private storage for its non-root user. No host filesystem directory is served publicly. Docker/Compose execution remains unverified on the current host; native PostgreSQL/disk/HTTP checks are recorded separately.

Run [PostgreSQL tests](PERSISTENCE.md) with a disposable `_test` database and `uv run --frozen pytest tests --cov=app --cov-config=pyproject.toml`. Coverage includes `thread` and `greenlet` concurrency as required for SQLAlchemy's async bridge; [coverage.py documentation](https://coverage.readthedocs.io/en/latest/commands/cmd_run.html) explains why those settings matter. Optional native HTTP verification: run the API against disposable PostgreSQL and isolated storage, then `backend/.venv/Scripts/python.exe scripts/smoke_u04.py` from root. It uploads synthetic U00 PDF/DOCX fixtures, checks exact original bytes, failed replacement preservation and reset, recording no bearer values.

See the [U04 specification](../specs/units/U04-file-upload/spec.md) and [actual report](../specs/units/U04-file-upload/test-report.md). U05 and subsequent work require separate authorization.
