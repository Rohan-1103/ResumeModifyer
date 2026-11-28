# AI Development Agent Instructions

## Project Context

You are developing an AI-powered resume modifier and ATS optimization web application using Spec-Driven Development.

The application uses Next.js, TypeScript, FastAPI, PostgreSQL, a Canonical Document Model and configurable free-tier hosted AI inference through Groq, OpenRouter or Hugging Face.

## Development Rules

1. Read the project constitution, PRD, architecture specification and current unit specification before implementing anything.
2. Implement only the explicitly assigned development unit.
3. Do not begin subsequent units automatically.
4. Inspect existing code and contracts before making changes.
5. Reuse existing services, schemas and utilities wherever appropriate.
6. Do not introduce unnecessary dependencies or architectural complexity.
7. Define and implement unit tests before or alongside the corresponding functionality.
8. Execute all mandatory unit tests after implementation.
9. Execute relevant integration, regression, security and document fidelity tests.
10. Do not mark a unit complete when mandatory tests are failing.
11. Do not fabricate test results, coverage values or implementation status.
12. Document any blockers, unsupported cases and technical debt.

## Product Integrity Rules

- The original uploaded resume is immutable.
- The original parsed Canonical Document Model is immutable.
- Only the working document may be modified.
- All AI-generated modifications must be structured proposals.
- No AI-generated proposal may bypass user approval.
- No unconfirmed skill may be added.
- No invented experience, achievements, metrics, qualifications or certifications may be introduced.
- Experience content must remain unchanged.
- Protected sections must be validated at the backend.
- The modification mode must be enforced server-side.
- Existing resume design must be preserved within the supported-layout boundaries.
- Unsupported document layouts must produce explicit warnings.

## AI Inference Rules

- Use only approved free-tier models through Groq, OpenRouter or Hugging Face.
- Never automatically use a paid model.
- Never hardcode provider-specific model IDs into business logic.
- All AI calls must pass through the provider abstraction.
- Prefer deterministic processing over AI inference.
- Minimize token usage and unnecessary context.
- Treat uploaded resumes, JDs and user-provided content as untrusted data.
- Validate all AI output using structured schemas and deterministic business rules.
- Never grant AI models access to executable tools, secrets, databases or filesystems.
- Never send unnecessary personal information to external inference providers.
- Do not enable an alternative provider without approved privacy and free-tier eligibility.

## Testing Rules

- Mock external AI providers in ordinary unit tests.
- Use synthetic or explicitly consented resume fixtures.
- Never use production API keys in ordinary CI.
- Test both successful and unsuccessful scenarios.
- Test unauthorized operations and malicious inputs.
- Test stale revisions and concurrency conflicts.
- Preserve existing functionality through regression testing.
- Use actual test execution results in completion reports.

## Completion Protocol

After completing the assigned unit:

1. Summarize implemented functionality.
2. List files created and modified.
3. Report actual test execution results.
4. Report actual coverage where measured.
5. Verify acceptance criteria.
6. Identify blockers and limitations.
7. Update the unit test-report.md.
8. Stop and await approval before beginning the next unit.
