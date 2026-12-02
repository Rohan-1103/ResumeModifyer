# U11 contracts

Executable contracts are `backend/app/protection/contracts.py`, `service.py`, `persistence.py` and the extracted `canonical_protected_content` in `app/cdm/baseline.py`. See [PROTECTION.md](../../../docs/PROTECTION.md).

- `canonical_protected_content(Document) -> str`: exact policy-1.0 canonical JSON; `protected_digest` continues hashing identical UTF-8 bytes. No normalization, source mutation or stored-hash migration.
- `OperationBatch`: source UUID/revision/full digest with bounded typed inspection footprints. Content intent operations: replace_content/insert/delete/reorder/move; formatting: explicit bounded StyleDelta only. No executable patch payload or content application.
- `validate_operations(OriginalDocument, current, batch, mode) -> ProtectionCheck`: original/server-mode locks and target/source binding. No client editable/protected fields or arbitrary mode from a public adapter.
- `validate_completed_document(OriginalDocument, current, candidate, mode, expected_revision) -> ProtectionCheck`: original-current integrity plus independent current-candidate protected projection, immutable metadata and bounded permitted formatting effects. Candidate revision current/current+1 only.
- Owned adapters resolve active workflow/resume through existing repositories, read stored A/B mode, verify baseline/source/hash/revision, and call the same guard. Owner ID is trusted session-layer input. No new transaction writes/commit.
- Frozen ProtectionCheck binds current identity/revision/digest/effective protected hash/mode and optional exact candidate digest. `protection_passed` literal true; `grants_edit_permission` literal false. A receipt is not a write capability, approval, skill/fact validation or proof of visual fidelity.

Fixed failure categories: invalid document/intent/mode/original, unavailable baseline/analysis, unknown/protected operation target, stale intent/revision conflict, changed protected content/metadata/section policy/provenance, forbidden or locked formatting. Existing ResourceNotFound hides wrong-owner/inactive resources. Future U22 must revalidate and perform atomic CAS with approval/evidence checks. No CDM schema, repository, migration, public API or dependency changes.
