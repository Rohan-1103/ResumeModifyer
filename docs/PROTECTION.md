# Protected-content validation (U11)

`app.protection` checks proposed operation footprints and completed candidate documents against a trusted immutable original and current working document. It never applies a patch, saves a document, approves a proposal, confirms skills or validates factual claims. Passing protection is one necessary check for the future patch/approval workflow, not permission to modify anything.

```python
from app.cdm.baseline import OriginalDocument, canonical_protected_content, protected_digest
from app.protection.service import validate_operations, validate_completed_document

# original/current and mode must come from trusted backend state.
projection = canonical_protected_content(original.document)
checksum = protected_digest(original.document)
intent_check = validate_operations(original, current, operation_batch, mode="A")
candidate_check = validate_completed_document(
    original, current, candidate, mode="A", expected_revision=current.revision,
)
assert candidate_check.grants_edit_permission is False
```

Use `validate_owned_operations(transaction, owner_id, workflow_id, batch)` or `validate_owned_document(transaction, owner_id, workflow_id, candidate, expected_revision)` from `app.protection.persistence` for owned database state. The owner ID must be resolved by the existing session/authentication layer. The adapter loads an active owned workflow and its active owned resume, reads the mode from the stored workflow, validates original source identity/protected checksum and revision consistency, then runs the guard. A request cannot supply a different mode or baseline through this adapter. It reads but does not commit/write/flush candidate changes. Pending or inconsistent baselines fail closed.

## Canonical representation and trusted locks

`canonical_protected_content` exposes the same deterministic JSON previously hashed by U05. Policy remains **1.0**, and original PDF/DOCX fixture hashes are exactly compatible with the committed U05 implementation. SHA-256 operates on UTF-8 canonical JSON with sorted keys, ordered arrays and no Unicode/whitespace normalization. It retains section identity/type/heading, block identity/type, exact paragraph text and hyperlink ranges/destinations, list identity/order/start/items, table row/cell/span structure, image asset identity/alt text, break semantics and locked skill categories. Run splitting with unchanged logical text/link ranges does not alter this representation.

Styles, run IDs, layout dimensions and source-reference metadata are excluded from the formatting-independent checksum. That exclusion does not authorize changing them: the completed-document guard independently validates policy, provenance and formatting. Hash equality alone is insufficient.

Original content protection and additional locks remain authoritative. Experience, education, projects, certifications, header, additional and unknown sections cannot be unlocked by frontend flags. U09 is recomputed from the original and may only strengthen locks. An ambiguous/review/protected semantic span conservatively locks its entire containing source section. U09 failure or work limits fail the guard rather than skipping analysis. Originally protected parser sections remain protected even if a later label resembles Skills; no reclassification/unlock mechanism is added in U11.

Mode **A** additionally preserves the current Professional Summary; mode **B** leaves only originally eligible Summary/Technical Skills content outside the protected projection. A previously accepted Mode B summary is preserved as the current summary when switching to A. Neither mode permits experience/education/project/certification content changes. A/B are the existing workflow database values; the request's editable/protected flags never define policy.

## Proposed operations

`OperationBatch` binds document UUID, current revision and full canonical digest, with 1–100 typed inspection intents. Content intents describe replace_content, insert, delete, reorder or move and identify the target, any affected IDs and a required move destination. All addressed nodes are checked, including sections, nested table rows/cells, list items and text runs. Unknown targets, protected owners, stale source/revision bindings and invalid descriptors are rejected.

These descriptors are **not U22 executable patch payloads**. They contain no replacement text/HTML/tools. U22 must derive complete footprints from validated actual operations server-side, not trust an untrusted affected-ID list as complete. Completed candidate validation is required independently; a harmless claimed intent cannot authorize a different malicious result.

Formatting intents contain only a typed `StyleDelta`, with at least one explicit non-null value. Unknown fields, content payloads, arbitrary editable flags and unsupported operation names fail validation. A direct style-ID target accounts for every section inheriting that shared style. Per-node intents inspect that node's effective inherited style; any actual shared-style effect must still pass completed validation.

## Completed document and formatting checks

The guard first verifies that current working content still preserves the original's protected projection, then compares the completed candidate against current plus mode locks. Candidate revision must be current or exactly current+1; skipped/stale revisions fail. The expected revision must be the current integer, never a boolean. Result receipts bind the validated current digest and, for completed checks, the candidate digest. Receipts are diagnostic and not signed mutation capabilities.

Source UUID/hash/format, layout, evidence/assets, warnings/confidence/status, default style, section IDs/order/types/headings/flags/locks and stable source/evidence references remain unchanged. Existing style IDs remain fixed. New sections/styles, image resizing, table width/layout changes and provenance rewriting are outside this initial policy. New content/source evidence workflows must extend these contracts explicitly in their assigned units rather than bypassing them.

The initial server formatting allowlist is:

| Field | Allowed changed value |
| --- | --- |
| font_size_pt | 8–36pt |
| space_before_pt, space_after_pt | 0–36pt |
| line_height_pt | 8–72pt, and at least the resulting font size |

Other style changes (font family, color, weight, italic, indentation, etc.) are denied for now. Existing values outside this allowlist can remain unchanged; they are not silently repaired. Clearing an explicit value is not a formatting operation. `formatting_editable=false` prevents changes through shared styles, style-reference rebinding and run restructuring. Pure allowed run splits can preserve logical text; new runs may reuse source/evidence metadata already present in that section. Completed checks compare effective styles over unchanged paragraph text ranges so moving text into an already-existing hidden run cannot evade validation while retaining the same checksum.

This policy establishes content integrity, not rendering fidelity. A legal font/spacing change may still overflow or alter design; independent [U10 reconstruction/fidelity](RECONSTRUCTION.md) checks and user approval remain required. No text is normalized, shrunk, clipped or rewritten by U11.

## Integration and limits

All results have `protection_passed=True` only on success and `grants_edit_permission=False`. Failure raises a fixed `ProtectionError` code, without resume content or raw Pydantic/database errors. Schemas reject unknown fields and bound identifiers/collections; CDM 10MiB/10,000-node/depth limits and U09's analysis limits remain in effect. No new dependency, database migration, HTTP editor endpoint or AI/provider connection is introduced.

The owned adapter is a read-only snapshot check. Future U22 writers must resolve live ownership/workflow state, revalidate operations and the exact completed candidate within their transaction, enforce confirmations/approvals/factual policy, and use atomic revision compare-and-swap. A previously issued U11 receipt must never authorize a later write by itself. Existing low-level repository write methods are internal storage primitives, not public authorization paths.

See [U11 specification](../specs/units/U11-protected-content/spec.md) and [actual report](../specs/units/U11-protected-content/test-report.md) for test evidence, checksum compatibility and remaining integration/environment limitations.
