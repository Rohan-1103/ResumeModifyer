# U09 contracts

The executable contracts are `backend/app/sections/contracts.py`, `optional.py` and `service.py`; usage and conservative behavior are documented in [SECTIONS.md](../../../docs/SECTIONS.md).

- `identify_sections(Document) -> SectionAnalysis`: validate/copy CDM, identify aliases/typography/boundaries, retain exact categories, return protected sidecar annotations only.
- `validate_analysis(Document, SectionAnalysis) -> None`: compare against recomputed deterministic analysis; stale or forged values raise `SectionAnalysisConflict` with a fixed sanitized message.
- Frozen `SectionAnalysis`: document/source/revision/canonical digest, source leaf order, annotations, presence, retained CDM categories, optional requests; `grants_edit_permission` is literal false.
- Frozen `SectionAnnotation`: stable distinct section ID, normalized SectionType, proposed types, original heading, source leaf members/scope/reference, reasons/review, categories; `content_protected` is literal true. Every leaf belongs to exactly one annotation. Heading and category references must belong to their annotation.
- Frozen `Category`/`TextSlice`: stable source-derived category ID/kind/original label and exact paragraph spans; half-open Unicode codepoint offsets and exact extent validated. No skills are added or confirmed.
- Frozen `ClassificationRequest`/`ClassificationSuggestion` plus `OptionalSectionClassifier` protocol: source-bound typed interface only, with no invocation or application. Requests omit body text and arbitrary unknown labels. Binding is validated, but interface typing does not authorize future suggestions.

No HTTP, SQL, CDM schema, transaction, provider or dependency changes. Existing U05 protected source remains authoritative. No classification is an edit permission. All review reasons, resource bounds and unsupported cases are described in SECTIONS.md.
