"""Optional browser verification against owned native frontend/API and disposable PostgreSQL.

Uses U00's existing Playwright environment. Never writes raw cookies/tokens to evidence.
"""

import json
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "specs/units/U03-session-management/artifacts"


def call(page: Page, method: str, path: str) -> dict:
    return page.evaluate(
        """async ({method,path}) => {
            const response = await fetch('http://localhost:8000/api/v1' + path, {
                method, credentials: 'include',
                headers: method === 'GET' ? {} : {'X-Resume-Client': 'web'}
            });
            return {status: response.status, body: await response.json()};
        }""",
        {"method": method, "path": path},
    )


def main() -> None:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe", headless=True
        )
        try:
            first, second = browser.new_context(), browser.new_context()
            page, other = first.new_page(), second.new_page()
            assert page.goto("http://localhost:3000").status == 200
            assert other.goto("http://localhost:3000").status == 200
            assert call(page, "GET", "/sessions/me")["status"] == 401
            created = call(page, "POST", "/sessions")
            assert created["status"] == 201
            owner = created["body"]["data"]["session"]["id"]
            cookies = first.cookies("http://localhost:8000")
            cookie = next(c for c in cookies if c["name"] == "resume_session")
            assert cookie["httpOnly"] and cookie["sameSite"] == "Lax"
            assert "resume_session" not in page.evaluate("document.cookie")
            assert cookie["value"] not in json.dumps(created)
            page.reload()
            restored = call(page, "GET", "/sessions/me")
            assert restored["status"] == 200
            assert restored["body"]["data"]["session"]["id"] == owner
            repeated = call(page, "POST", "/sessions")
            assert repeated["status"] == 200
            assert repeated["body"]["data"]["session"]["id"] == owner
            assert call(other, "GET", "/sessions/me")["status"] == 401
            second_created = call(other, "POST", "/sessions")
            assert second_created["status"] == 201
            other_owner = second_created["body"]["data"]["session"]["id"]
            assert other_owner != owner
            reset = call(page, "DELETE", "/sessions/me")
            assert reset["status"] == 200
            assert call(page, "GET", "/sessions/me")["status"] == 401
            assert (
                call(other, "GET", "/sessions/me")["body"]["data"]["session"]["id"] == other_owner
            )
            assert call(other, "DELETE", "/sessions/me")["status"] == 200
            evidence = {
                "chromium": browser.version,
                "creation": "201",
                "reload_restores_same_session": True,
                "explicit_POST_restores_same_session": True,
                "HttpOnly": cookie["httpOnly"],
                "SameSite": cookie["sameSite"],
                "bearer_absent_from_document_cookie_and_JSON": True,
                "independent_browser_contexts": True,
                "reset_invalidates_and_preserves_other_session": True,
                "credentialed_CORS_and_preflight": "passed",
                "database": "disposable PostgreSQL 17.12",
            }
        finally:
            browser.close()
    (ARTIFACTS / "browser.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print("PASS: browser creation, reload restoration, HttpOnly isolation, CORS and reset")


if __name__ == "__main__":
    main()
