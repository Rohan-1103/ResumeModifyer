# Section identification (U09)

`app.sections.service.identify_sections(document)` returns a frozen `SectionAnalysis` over a validated U05 CDM. It performs no database writes and returns no modified document. `validate_analysis(document, analysis)` recomputes the deterministic result and rejects stale revisions, source changes or forged annotations with `SectionAnalysisConflict("STALE_OR_INVALID_SECTION_ANALYSIS")`.

```python
from app.sections.service import identify_sections, validate_analysis

analysis = identify_sections(document)
validate_analysis(document, analysis)
```

The result is bound to document UUID, original source SHA-256, revision and full canonical digest. Stable UUID-derived annotation IDs distinguish duplicate headings. `source_order` and section membership cover every leaf exactly once; source references and scopes retain traceability through tables/lists. Container nodes remain in the unchanged CDM. Empty declared source sections have separate metadata annotations.

## Recognition and protection

English aliases include Skills/Technical Competencies, Career Objective and Employment History. NFKC/case/whitespace normalization applies only to label matching. Original heading spelling and all body text remain exact. Bold or relatively larger short headings suggest unknown boundaries; links, list paragraphs and multiline/long prose are excluded. PDF headings in the outer 2% of page height require positional review. Typography uses observed style sizes, with an 11pt fallback when size is unknown.

Body context spans pages and native DOCX sections. One-column tables share their own heading domain; multi-column tables isolate cells. DOCX headers/footers and other nonbody stories do not create editable-looking body sections. Protected source types and detected experience/education/projects/certifications/additional context cannot be relabeled summary/skills. Editable-looking headings after protected context remain unknown with review reasons. Recognized employment date ranges also downgrade editable-looking spans and protect following context. This conservative policy can flag a legitimate Skills section appearing after Experience.

Every annotation has `content_protected=True`; the result has `grants_edit_permission=False`. A semantic label is not edit authorization, factual confirmation or approval. U09 never changes CDM types/protection flags, original/working snapshots, styles, geometry, lists/tables, protected hashes or revisions. Later mutation services must independently enforce mode, protected experience and explicit user approval.

`presence` reports present, absent or ambiguous for known section types. Review reasons are UNKNOWN_HEADING, AMBIGUOUS_HEADING, PROTECTED_CONTEXT, EXPERIENCE_EVIDENCE, UNVERIFIED_SOURCE, POSITION_REVIEW and EMPTY_SECTION. OCR candidates and source/layout warnings remain review-only. Exact category snippets may be retained when UNVERIFIED_SOURCE is the only reason; their retention does not verify the source.

## Skill subcategories

Within an otherwise unambiguous technical_skills span, explicit category aliases identify programming languages, frameworks, databases, tools, cloud, DevOps and operating systems. Inline colon/fullwidth-colon labels and standalone category labels are supported. Values split only at commas, semicolons or explicit bullet separators. CI/CD, C++ and .NET remain intact. Each heading/value has its original paragraph ID and half-open Python Unicode codepoint offsets (`text[start:end]`), not UTF-8 byte or JavaScript UTF-16 offsets.

These are exact source snippets, not confirmed skills. No technology names, synonyms, possession, metrics or qualifications are inferred. Existing CDM SkillCategory values are retained separately. Unknown categories are not invented; arbitrary prose is not semantically interpreted as a technology list.

## Limits and optional classification

Existing CDM validation/budgets apply first. Analysis additionally caps 2,000 leaves, 500 annotations and 2,000 extracted category values across the result. Exceeding a cap raises `ValueError("SECTION_ANALYSIS_LIMIT")`, without returning a partial result or changing the input.

`app.sections.optional.OptionalSectionClassifier` and `ClassificationSuggestion` define only a disconnected typed interface. Requests carry source binding, IDs, structural reasons and allowed types. Only an allowlisted ambiguous label can be included; arbitrary unknown headings and body text are excluded. No provider/model, network call, executable tool, credentials or suggestion application exists. Connect only after U12/U13 privacy/free-tier provider infrastructure is approved, with validation and user approval still required.

This is an English heuristic classifier, not a universal semantic parser. Unknown languages, unusual headings, ambiguous layouts and experience-like subheadings require review. Date evidence is intentionally limited and cannot establish factual truth. No public endpoint, persistence schema, migration, frontend integration or new dependency is added in U09. See the [unit report](../specs/units/U09-section-identification/test-report.md) for actual verification and retained environment limitations.
