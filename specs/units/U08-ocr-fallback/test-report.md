# U08 test report

Implementation/final native verification: **2026-11-30, Asia/Calcutta**. Authorization: user's “Complete the U08”, against PRD Unit U08/8.1, architecture, constitution and U04/U05/U06/U07 contracts.

**Status: PASS for mandatory native U08 acceptance; optional Linux container verification BLOCKED by Docker's datastore.** All mandatory pytest/Vitest cases pass without skips. U09 has not started. No deployment or hosted CI success is claimed.

## Implemented functionality

Added offline Tesseract fallback using tesserocr's native API inside the existing memory-capped worker, without spawning executable children or weakening U04's process restrictions. Only pages with no native text or insufficient decoding confidence receive OCR. Existing native pages remain intact. Selected pages render with DPI/edge/pixel bounds; only entirely white rasters are empty, while faint/nonblank unrecognized pages require review.

The adapter validates actual Tesseract TSV words, coordinates, grouping/order and confidence. It maps raster coordinates to original unrotated PDF points and reuses U06's conservative reading-order helper. Word confidence is the real native score divided by 100; page confidence is a recognized-character-weighted mean. Low mean/word scores produce explicit review reasons. Rotation and unknown orientation are flagged rather than silently assumed correct. No text is dropped merely because its score is low.

Every recovered result exposes **candidate**, with **document=null**, regardless of high confidence. Low-confidence text cannot be used through the original-document result field: OriginalDocument validation rejects null. Candidate content remains unknown/protected, source-bound, structurally validated CDM 1.0 with explicit unknown fonts/layout/review warnings. It is not an approved baseline; later human confirmation/correction is required before any authoritative initialization. Original bytes, native values and existing baselines are unchanged.

Added OCR settings/factory, reproducible checksum-pinned English model bootstrap, container/CI provisioning and enabled pending-scan admission. Safe scans upload with known page count, OCR_REQUIRED and no original/working CDM or protected hash. Disabled OCR returns an actionable unsupported-input message. Missing/corrupt models return OCR_UNAVAILABLE without deleting an admitted original. No public OCR endpoint, job orchestration, confirmation UI, semantic section classification, reconstruction, export, hosted inference or paid fallback was added.

Temporary images live in the parent's private parsing directory and are removed on success/error/timeout/cancellation. The parent validates candidate/native source UUID/hash/format/revision, limits output, strips secrets, reaps the worker and cleans nested temporary images. Tesseract recognition has a per-page timeout; the entire worker also has a hard parent deadline and memory bound. Model loading is local and checksum-validated during processing; public model download happens only in explicit developer/build setup.

## Files created for U08

- `backend/app/parsing/ocr.py`, `ocr_engine.py`, `ocr_contracts.py`.
- `backend/scripts/fetch_ocr_models.py`, `backend/ocr-models.json`.
- `backend/tests/unit/test_ocr.py`, `test_ocr_engine.py`, `test_ocr_boundaries.py`.
- `backend/tests/integration/test_ocr_service.py`.
- `docs/OCR.md`.
- `specs/units/U08-ocr-fallback/spec.md`, `contracts.md`, `plan.md`, `acceptance.md`, `tasks.md`, this report, eight evidence snapshots and evidence README.

## Files modified for U08

- `backend/app/parsing/pdf.py`: worker-internal retain_scanned support for assembling mixed-page candidates; default behavior remains unchanged.
- `backend/app/parsing/service.py`, `worker.py`: OCR dispatch through the shared process lifecycle and source validation; other public parser APIs retained.
- `backend/app/core/config.py`: bounded OCR configuration; `OCRLimits.from_settings` forwards only relevant, nonsecret values.
- `backend/app/uploads/inspection.py`, `worker.py`: known page count with scanned inspection results, enabled pending-scan admission and explicit disabled error.
- `backend/tests/conftest.py`: synthetic scan/raster fixture and explicit real-model fixture.
- `backend/tests/persistence/test_uploads.py`: owned pending-scan admission test; historical scan-rejection test now explicitly disables OCR.
- `backend/pyproject.toml`, `backend/uv.lock`: tesserocr **2.13.0**, one new installed dependency; no existing locked versions changed. Mypy native-binding override added. Frozen offline sync checks **53 installed packages**.
- `backend/Dockerfile`, `.github/workflows/ci.yml`, `docker-compose.yml`: model provisioning and backend-only OCR environment configuration.
- `.env.example`, `.gitignore`: OCR settings and ignored model/scratch paths.
- `README.md`, `docs/DEVELOPMENT.md`, `docs/UPLOADS.md`, `docs/PDF-PARSING.md`: current stage, model setup, admission/review boundaries and actual container limitation.

Earlier uncommitted U06/U07 changes were preserved. Git's diff against HEAD includes them; this list identifies U08-specific changes. U07's prior upload-open cancellation correction is unchanged. CDM schemas, protected baseline/repositories/migrations, frontend source, U00 source/fixtures and prior unit reports are unchanged.

## Final actual tests

| Category | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Backend unit/adversarial | 344 | 0 | 0 |
| Backend HTTP/adapter/native OCR/fidelity integration | 39 | 0 | 0 |
| Backend real PostgreSQL | 117 | 0 | 0 |
| Backend existing security | 5 | 0 | 0 |
| **Backend total** | **505** | **0** | **0** |
| Frontend regression | 23 | 0 | 0 |
| U00 native document fidelity | 80 | 0 | 0 |
| **Unique test total** | **608** | **0** | **0** |

U08 adds **52 cases** beyond U07's 556: 46 unit/adversarial, five actual OCR-worker integrations and one PostgreSQL/HTTP pending-scan admission case. Final backend **505 passed in 124.08 seconds**, frontend **23 in 6.35 seconds**, U00 **80 in 110.43 seconds**. Existing Starlette HTTPX TestClient deprecation warning remains. Security/fidelity cases are not double-counted. No production documents, user data, provider keys or external inference were used.

Real integrations cover clear English recognition/confidence/coordinates, mixed native/scanned inputs, blank/disabled outcomes, actual outer timeout/reaping and rotated scans that remain unverified. Unit tests additionally control low confidence, native recognition timeout, invalid TSV/model output, missing/corrupt models, faint ink, malicious/encrypted PDFs, configuration bounds, resource limits, source binding and nested-image cleanup. API/threshold mocks do not substitute for real native-engine integration.

Final backend command from backend/, with TEST_DATABASE_URL set to the dedicated disposable database and TEST_OCR_TESSDATA_PATH to the absolute verified resources/tessdata directory:

```powershell
.venv/Scripts/python.exe -m pytest tests -q --basetemp=../specs/units/U08-ocr-fallback/artifacts/backend-final --cov=app --cov-report=term-missing --cov-report=json:../specs/units/U08-ocr-fallback/artifacts/backend-coverage.json --junitxml=../specs/units/U08-ocr-fallback/artifacts/backend-tests.xml --tb=short
```

Frontend: `npm run test:coverage -- --reporter=default --reporter=junit --outputFile=../specs/units/U08-ocr-fallback/artifacts/frontend-tests.xml`. U00, from root: `.venv-u00/Scripts/python.exe -m pytest experiments/document_feasibility/tests -q --basetemp=specs/units/U08-ocr-fallback/artifacts/u00 --junitxml=specs/units/U08-ocr-fallback/artifacts/u00-regression.xml --tb=short`.

## Actual coverage/static checks

- Backend statements **2806/2890 = 97.0934%**, branches **842/912 = 92.3246%**, combined **95.9495%**, exceeding 80%.
- OCR core statements **258/264**, branches **81/86**, combined **96.8571%**, exceeding 90%. Adapter and result/configuration contracts are **100%** measured Python statements/branches; page recovery is above 90%. This is not C++/model-accuracy coverage.
- Shared process service and existing protected baseline/projection/initializer remain at **100%** measured statements/branches.
- Frontend measured scope: **51/51 statements**, **44/44 lines**, **12/12 functions**, **34/36 branches = 94.4444%**.
- Ruff lint/format pass for **82 backend Python files**; strict mypy passes **46 app files**. Frozen offline dependency sync and `git diff --check` pass.

## Acceptance verification

| Gate | Actual verification |
| --- | --- |
| U08-T01 clear scan | Real Tesseract recognizes expected synthetic English text with actual confidence/geometry; source-bound validated candidate remains unverified |
| U08-T02 low confidence | Known low score produces LOW_OCR_CONFIDENCE, low_confidence page status and no original document; all words remain in candidate |
| U08-T03 rotation | Metadata rotation and all nonblank scan orientation are explicitly flagged; actual rotated input never yields a verified original |
| U08-T04 blank | Entirely white raster produces empty-page status with no OCR call/candidate; faint nonwhite input instead requires OCR/review |
| U08-T05 mixed pages | Only scanned/insufficient-native pages invoke OCR; native pages/ordering/text remain unchanged |
| U08-T06 timeout | Native recognition timeout maps to OCR_TIMEOUT; actual process timeout returns PROCESSING_TIMEOUT and reaps worker |
| U08-T07 disabled | OCR_DISABLED provides explicit unsupported result; disabled upload error advises enabling/replacement; native-only PDFs still parse |
| U08-T08 cleanup | Images exist during processing and are removed after success/native errors; nested scratch files and actual timed-out workers are cleaned |
| Integrity/security | Source bytes/hash/UUID/revision retained, unsafe/encrypted/invalid sources rejected, candidate source spoofing blocked, frozen review/page invariants enforced |
| Pending persistence | Actual owned scan admitted with known pages/OCR_REQUIRED while original/working/protected hash remain null; previous ownership/stale/concurrent/rollback tests pass |
| Regressions | Existing native PDF/DOCX behavior, full PostgreSQL/security suite, frontend tests and all 80 U00 fidelity tests pass |

## Model/environment and corrections

Python **3.12.14**, tesserocr **2.13.0**, bundled native engine **Tesseract 5.5.4**, official tessdata_fast **4.1.0 English**, **4,113,088 bytes**, SHA-256 **7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2**. The exact developer/CI bootstrap command ran successfully and runtime hash checks passed. No system Tesseract installation or new executable-child allowance was required.

The real engine revealed that TessBaseAPI TSV returns data rows without the CLI renderer's header. The adapter now adds the fixed header before strict parsing; mocks reflect the actual API rather than masking the difference. A floating-point aggregate assertion uses approximate comparison while preserving raw native scores. An initial pytest setup lacked its workspace basetemp parent; final runs use an explicitly created artifacts directory and native permissions. Faint-page review was added after tightening blank detection to exactly white, preventing near-white visible marks being silently lost. All final tests were rerun after the final code change.

PostgreSQL **17.12** reused the verified portable workspace tools and existing nonprivileged **u06_owner** role (**rolsuper=false, rolcreatedb=false, rolcreaterole=false**) with a new **resume_modifier_u08_test** database, loopback **127.0.0.1:55432** and migration head **0002**. No role password changed or system database/service was used. Cluster stopped cleanly after final verification.

## Container limitation

Docker **29.9.3** is now available, unlike earlier-unit observations. `docker compose --env-file .env.example config --quiet` passes with OCR settings. A real backend image build downloaded base images but failed before uv sync executed because Docker's libnetwork state store reported I/O failure. Retrying with host networking failed writing containerd metadata because its filesystem was read-only. This is a host infrastructure block, not an observed dependency/application failure.

No image-build success, Linux OCR smoke, complete Compose runtime or hosted CI pass is claimed. A prepared synthetic Linux smoke was not executed. No Docker datastore deletion, service/VM restart or WSL repair was attempted. Container/CI provisioning files are complete and model bootstrap was verified natively; Linux runtime needs verification after the host Docker datastore is healthy. These optional environment checks are separate from the passing mandatory native U08 gate.

## Limitations and unit boundary

Only English printed OCR with the pinned model is currently provisioned. Confidence is a heuristic and cannot verify factual claims, names, dates, skills or metrics. All recovered text stays an unverified candidate. Human correction/confirmation and authoritative candidate persistence remain future workflow/reconstruction responsibilities; directly feeding candidate to U05's initializer is outside this contract. There is no OCR candidate-to-baseline approval bypass in U08.

Orientation is flagged rather than automatically corrected; no OSD, deskew, handwriting or multilingual support is claimed. Reading order is conservative, spaces between OCR words are reconstructed, fonts/table structure/original design are unknown and unsupported-layout warnings remain. Only entirely white pages are certainly empty; off-white/noisy pages can require replacement. Scores from native decoding and OCR have different meanings; their minimum is an operational review signal, not a calibrated document accuracy probability.

Word/page/text/raster/TSV/CDM budgets can reject complex inputs. Worker caps are not an OS filesystem/network sandbox. Original source remains immutable; native decoding/protection schemas are unchanged. Enabled uploads stay pending, even if language data is temporarily missing; errors preserve the original. No public OCR endpoint/UI, automatic baseline write, semantic section classification, LLM/proposals, editing, reconstruction or export is implemented. U09 has not started.

Evidence: [backend tests](evidence/backend-tests.xml), [backend coverage](evidence/backend-coverage.json), [frontend tests](evidence/frontend-tests.xml), [frontend coverage](evidence/frontend-coverage.json), [U00 fidelity](evidence/u00-regression.xml), [PostgreSQL environment](evidence/postgres.json), [OCR runtime/model](evidence/ocr-runtime.json), [container block](evidence/container.json). Full boundaries: [contracts](contracts.md).

Branch **codex/u08-ocr-fallback**. Work remains uncommitted and reviewable, preserving previous U06/U07 changes. No push/deployment is claimed. Stop and await a new explicit assignment before U09.
