"""Optional real HTTP/browser verification; use the existing U00 Playwright environment.

Start U01 backend/frontend first. No uploaded documents, hosted inference or keys are used.
"""

import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen
from uuid import UUID

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "specs/units/U01-application-foundation/artifacts"


def request_json(path: str) -> tuple[int, dict]:
    try:
        with urlopen(f"http://127.0.0.1:8000{path}", timeout=5) as result:
            return result.status, json.load(result)
    except HTTPError as error:
        return error.code, json.load(error)


def main() -> None:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    status, health = request_json("/api/v1/health")
    assert status == 200 and health["data"]["status"] == "ok"
    UUID(health["meta"]["request_id"])
    status, ready = request_json("/api/v1/ready")
    assert status == 503 and ready["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert "local-only" not in json.dumps(ready)
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe", headless=True
        )
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page.on("pageerror", lambda error: errors.append(str(error)))
            assert page.goto("http://localhost:3000").status == 200
            page.get_by_role("button", name="Check connection").click()
            page.get_by_role("status").filter(has_text="Service connected.").wait_for()
            page.screenshot(path=str(ARTIFACTS / "frontend-desktop.png"), full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(ARTIFACTS / "frontend-mobile.png"), full_page=True)
            page.route("**/api/v1/health", lambda route: route.abort())
            page.get_by_role("button", name="Check connection").click()
            page.get_by_role("status").filter(has_text="The service is unavailable").wait_for()
            page.unroute("**/api/v1/health")
            page.get_by_role("button", name="Check connection").click()
            page.get_by_role("status").filter(has_text="Service connected.").wait_for()
            assert not errors
            evidence = {
                "health": health,
                "readiness": ready,
                "desktop": "1440x1000",
                "mobile": "390x844",
                "horizontal_overflow": False,
                "connection_check": "passed",
                "error_and_retry": "passed",
                "unhandled_browser_errors": errors,
                "chromium": browser.version,
            }
        finally:
            browser.close()
    (ARTIFACTS / "smoke.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(
        "PASS: native health/readiness, desktop/mobile, connection, "
        "failure/retry and browser errors"
    )


if __name__ == "__main__":
    main()
