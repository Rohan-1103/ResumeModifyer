# U01 measured evidence

Recorded 2026-11-29:

- `backend-tests.xml`: 32 passing tests, no failures/errors/skips.
- `backend-coverage.json`: application statement/branch coverage, combined 97.8142%.
- `frontend-tests.xml`: 23 passing tests after clean frozen npm install.
- `frontend-coverage.json`: the explicitly configured UI/business-logic scope, 100% statements and 94.4444% branches.
- `u00-regression.xml`: 80 passing tests for the unchanged prior experiment.
- `smoke.json`: actual liveness/readiness and desktop/mobile browser connection/failure/retry results against owned local servers, with zero unhandled browser errors.

Large generated files, environments, build output and screenshots stay in the ignored `artifacts/` directory. Static Compose validation is not container execution. No Docker or hosted CI success is claimed by these files. See the adjacent unit test report for exact scope, commands and remaining verification.
