# U09 acceptance gates

| Requirement | Verification |
| --- | --- |
| T01 Skills | technical_skills alias |
| T02 Career Objective | professional_summary alias |
| T03 Employment History | experience alias |
| T04 Technical Competencies | technical_skills alias |
| T05 Subcategories | exact labels, values and source offsets retained |
| T06 Table heading | classification retains unchanged table structure |
| T07 Missing summary | explicit absent presence |
| T08 Unknown heading | unknown with review, arbitrary label excluded from optional requests |
| T09 Duplicate headings | distinct stable annotation IDs |
| T10 Ambiguity | protected review annotation and bound optional request |
| Integrity | source/structure/protected digest/revision unchanged; stale/forged annotations rejected |
| Experience safety | protected source/context and date evidence cannot yield editable authority |
| Optional classifier | interface only, no inference/provider/suggestion application |
| Regressions | mandatory backend/frontend/U00 suites pass without skips |
| Coverage | backend >=80%, section core >=90% measured combined statements/branches |

Actual results and limitations belong in test-report.md. U10 is outside this assignment.
