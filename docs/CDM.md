# Canonical Document Model 1.0

U05 defines the shared production data contract for future PDF/DOCX parsers, analysis, editors and renderers. It does not implement either parser. The [U00 feasibility model](../experiments/document_feasibility/models.py) is experiment-local `u00-1`; it is not silently converted to production `1.0`. Structural validity does not establish layout fidelity or authorize a document edit.

The [JSON Schema](../specs/units/U05-canonical-document-model/contracts/cdm-1.0.schema.json) and independent synthetic [PDF producer example](../backend/tests/fixtures/cdm/pdf.json) / [DOCX producer example](../backend/tests/fixtures/cdm/docx.json) are versioned alongside the Python implementation. These examples are hand-authored contract fixtures, not claims of actual file extraction. Both formats import the same `app.cdm.models` types without importing the other parser.

| Representation | Contract |
| --- | --- |
| Document | Explicit version, UUID/source format/source SHA-256, revision, layout/styles/ordered sections and provenance/protection/warning metadata |
| Layout | Point-based pages/margins/non-overlapping columns, explicit orientation/size and pagination verification |
| Content | Paragraphs/runs/links, nested tables with complete non-overlapping spans, nested lists, image asset references, page/section breaks and skill categories |
| Provenance | PDF page/bbox/column or safe DOCX package part/node path, evidence IDs and bounded confidence |
| Protection | Server-required protected section types plus optional additional locks; editable flags are metadata, not authorization |

The style registry stays a JSON object keyed by bounded IDs. All models are frozen, sequences are tuples, and the registry is defensively copied into a read-only mapping. Nested lists/tables/styles cannot mutate an original through ordinary object operations. Pydantic's [frozen flag alone is shallow](https://pydantic.dev/docs/validation/latest/concepts/models/#faux-immutability); this model does not leave mutable dictionaries/lists inside baseline values. `model_copy` also revalidates and detaches updates. Creating a new validated candidate is not modifying the old value or granting permission to persist it.

Use the bounded codec at untrusted boundaries:

```python
from app.cdm.codec import load_document, dump_document, document_data
from app.cdm.baseline import OriginalDocument, advance_revision

document = load_document(payload)  # JSON object, UTF-8 JSON string or bytes
original = OriginalDocument(document=document)  # requires revision 1
working = original.working_copy()  # independent validated snapshot
canonical = dump_document(working)
detached = document_data(working)  # ordinary JSON-compatible dict/list values
next_revision = advance_revision(working, expected_revision=1)  # content unchanged
```

The loader enforces 10 MiB, 10,000 nodes and 64 container levels, including actual UTF-8/escaping costs for canonical output. It rejects duplicate JSON keys, unordered/generator values, NaN/infinity, invalid extra fields, unknown block tags, unsafe link schemes, broken references and table/geometry inconsistencies. `CDMValidationError` exposes fixed codes and sanitized bounded issue paths/types, without input text, arbitrary keys or validator context. Unknown schema versions produce `UNSUPPORTED_SCHEMA_VERSION`. Trusted producers may call Pydantic validation directly, but must never log its raw structured errors/input.

Canonical output is UTF-8 JSON with compact separators, sorted object keys, finite validated values, normalized signed zero/color spelling, and original array/text order. Unicode normalization and whitespace trimming are not performed. Python-defined canonical encoding is deterministic for this contract; it is not an RFC 8785/cross-runtime floating-point guarantee. JSONB can reorder object keys without changing the canonical hash after decoding. The revision helper checks the expected positive revision and a bounded counter; it does not apply content changes.

IDs are globally unique across styles, sections, columns, blocks, runs, rows/cells, list items, categories, evidence and assets. References must resolve to the correct kind of node in the same document. Internal links target renderable anchors; source columns belong to the referenced page. Section boundaries can point only forward to a later section. `stable_node_id(document_id, kind, source_reference, ordinal)` supplies deterministic source-location IDs; confidence is excluded from identity. Later producers must use stable locations/ordinals and preserve logical reading order.

Pages have explicit dimensions/margins, and named sizes must agree with geometry. PDF page counts are verified; unpaginated DOCX can use a paper-layout blueprint and part/node locations without invented coordinates. Unverified DOCX pagination requires `DOCX_PAGE_COUNT_UNVERIFIED`. An unassessed layout requires `LAYOUT_REVIEW_REQUIRED`; unsupported layouts require `UNSUPPORTED_LAYOUT`. Missing font family/size can remain null only with `FONT_UNAVAILABLE`. Nothing silently substitutes a generic layout/font or upgrades the U00 fidelity boundary.

Image nodes contain bounded intrinsic metadata and a digest/reference, not embedded bytes, arbitrary URLs or local storage paths. Hyperlinks allow HTTP(S)/mailto or validated internal anchors, and are never fetched. User text, font names and other labels are inert data; future renderers must escape them for their output context rather than treat text as HTML/CSS/code. A confirmation evidence label is provenance metadata and cannot replace authoritative user confirmation records.

Sections outside professional summary/technical skills are content-protected by server policy. An explicit false flag cannot unlock experience, education, projects or unknown content. Additional locks only strengthen protection. `OriginalDocument.digest` hashes the complete canonical baseline; `protected_hash` hashes exact protected text/headings/structure/link targets/image identity while excluding purely stylistic/source-location metadata. Adjacent link runs can split for formatting without changing that protected projection. U11 exposes `canonical_protected_content` without changing policy-1.0 hashes and adds [operation/completed-document guards](PROTECTION.md), including independent formatting validation. Hashes and guard receipts never substitute for approval, skill/fact checks or later atomic patch application.

For a trusted future parser, the internal persistence adapter reuses U04's one-time pending state:

```python
from app.cdm.persistence import initialize_document

async with database.transaction() as transaction:
    await initialize_document(transaction, trusted_owner_id, resume_id, original)
```

The owner must come from authenticated server context/job ownership, never a client-supplied ID. The adapter verifies active ownership, revision 1, UUID, format, immutable upload fingerprint and known PDF page count. It conditionally writes independently allocated original/working JSONB values and the computed protected digest, without committing. Repeated/concurrent/late initialization cannot overwrite an original. Rollback leaves all three fields null/pending. U04's database trigger remains the final immutability boundary. Low-level U02 repository methods are trusted primitives, not public CDM-edit authorization. No migration or public CDM write API is added by U05.

An immutable Python model is not a security sandbox against deliberate reflection, base-class construction bypasses or trusted code rewriting memory. Public codecs/persistence revalidate candidates; PostgreSQL still prevents replacing an initialized original. Semantic factual correctness requires the actual deterministic parsers and later business-rule validation, not schema validation alone.

Run the [disposable PostgreSQL suite](PERSISTENCE.md) with `uv run --frozen pytest tests --cov=app --cov-config=pyproject.toml`. U05 tests cover both producer contracts, nested serialization, Unicode, protected projections, budgets, invalid inputs and actual one-time database initialization/rollback/concurrency. The exported schema's exact match to `Document.model_json_schema()` is tested; cross-reference/grid/protection rules require Python validation in addition to JSON Schema shape checks.

To regenerate the schema from `backend/` after an intentionally versioned contract change:

```powershell
@'
import json
from pathlib import Path
from app.cdm.models import Document
Path('../specs/units/U05-canonical-document-model/contracts/cdm-1.0.schema.json').write_text(
    json.dumps(Document.model_json_schema(), ensure_ascii=False, sort_keys=True, indent=2)+'\n',
    encoding='utf-8')
'@ | uv run --frozen python -
```

Update producer fixtures/tests and document version compatibility rather than silently weakening a schema. See [U05 requirements](../specs/units/U05-canonical-document-model/spec.md) and [actual verification report](../specs/units/U05-canonical-document-model/test-report.md). Production adapters now implement this unchanged schema: [U06 PDF](PDF-PARSING.md) and [U07 DOCX](DOCX-PARSING.md). Their extraction results require separate support/review assessment before later workflow integration initializes a baseline. [U09 section identification](SECTIONS.md) returns source-bound sidecar annotations without changing CDM section types, protection flags or revision; its labels never grant edit permission.
