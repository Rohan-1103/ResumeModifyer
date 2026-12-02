# U07 acceptance

- U07-T01–T11 pass for native paragraphs/runs, tables/lists/stories/sections/links, visibility, hostile XML/relationships and drawings.
- Supported source fixtures produce validated CDM 1.0 with stable IDs, exact active text, immutable byte identity and resolvable original part/element-child paths.
- Native layouts are explicitly unpaginated; warnings and metadata identify unsupported cases without silently substituting a template.
- Safe archive/XML validation precedes native loading. Process memory/time/output/text limits, source binding, cleanup and existing PDF compatibility pass.
- Actual PostgreSQL accepts owned real parser output through U05 and denies unauthorized/repeated initialization; existing stale/concurrent/rollback guards pass.
- Full backend/frontend/U00 regressions and static checks pass. Backend coverage >=80%, U07 parser core >=90%.
- Update test-report.md with actual evidence, file changes, acceptance and limitations; stop before U08.
