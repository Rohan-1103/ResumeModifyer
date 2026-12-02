# U06 retained evidence

Actual final local execution, 2026-11-30 (Asia/Calcutta): backend-tests.xml and backend-coverage.json; frontend-tests.xml and frontend-coverage.json; u00-regression.xml; postgres.json. Test XML contains framework-generated paths/timestamps and only synthetic test identities. Database evidence excludes passwords and connection URLs. Scratch data, generated PDFs and test credentials remain in ignored artifacts/cache directories, not deliverables.

Backend: 386 passed, zero failed/skipped, 61.42 seconds. Frontend: 23 passed, zero failed/skipped, 9.48 seconds. U00: 80 passed, zero failed/skipped, 53.62 seconds. Evidence reports the final execution rather than the earlier targeted runs. Coverage excludes subprocess execution unless corresponding code was also exercised directly; native worker behavior is independently tested by actual subprocess cases. No Docker, hosted CI, production deployment or arbitrary-document fidelity result is claimed.
